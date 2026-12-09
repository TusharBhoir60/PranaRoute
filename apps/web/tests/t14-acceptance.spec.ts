import { test as base, expect, type Browser, type Locator, type Page, type Response } from '@playwright/test'

const API = '/api/v1'
const ORIGIN = 'Andheri Station, Mumbai'
const CENTRAL = 'City Cardiac Center'
const METRO = 'Metro Heart Institute'
const FORTIS = 'Fortis Hospital Mulund'
const episode = (id: string) => id.slice(0, 8)

type Diagnostic = { category: string; message: string }
type Observe = (page: Page) => void

const test = base.extend<{ observe: Observe }>({
  observe: [async ({ page }, use, testInfo) => {
    const entries: Diagnostic[] = []
    const push = (category: string, message: string) => {
      if (entries.length >= 120) return
      entries.push({
        category,
        message: message
          .replace(/https?:\/\/[^\s)]+/g, (url) => new URL(url).pathname)
          .replace(/\b[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g, '[redacted]')
          .slice(0, 600),
      })
    }
    const observe = (target: Page) => {
      target.on('console', (msg) => push(`console.${msg.type()}`, msg.text()))
      target.on('pageerror', (err) => push('pageerror', err.message))
      target.on('requestfailed', (req) => push('requestfailed', `${req.method()} ${new URL(req.url()).pathname} ${req.failure()?.errorText}`))
      target.on('response', (res) => {
        if (res.status() >= 400) push('http', `${res.status()} ${res.request().method()} ${new URL(res.url()).pathname}`)
      })
      target.on('websocket', (ws) => {
        const path = new URL(ws.url()).pathname
        push('websocket', `Opened ${path}`)
        ws.on('close', () => push('websocket', `Closed ${path}`))
        ws.on('socketerror', (error) => push('websocket', `${path} ${error}`))
      })
    }
    observe(page)
    await use(observe)
    if (testInfo.status !== testInfo.expectedStatus) {
      await testInfo.attach('browser-diagnostics', { body: JSON.stringify(entries, null, 2), contentType: 'application/json' })
    }
  }, { auto: true }],
})

function actionResponse(page: Page, method: string, path: string): Promise<Response> {
  return page.waitForResponse((response) =>
    response.request().method() === method && new URL(response.url()).pathname === `${API}${path}`)
}

async function clickForResponse(page: Page, button: Locator, method: string, path: string, status: number) {
  const [response] = await Promise.all([actionResponse(page, method, path), button.click()])
  expect(response.status(), `${method} ${path}`).toBe(status)
  return response
}

async function signIn(page: Page, login: string, heading: string) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(login)
  await page.getByLabel('Password').fill('demo123')
  await clickForResponse(page, page.getByRole('button', { name: 'Sign In', exact: true }), 'POST', '/auth/login', 200)
  await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible()
  await expect(page.locator('.demo-banner').getByText('SYNTHETIC DEMO MODE', { exact: true })).toBeVisible()
}

async function asRole(browser: Browser, page: Page, observe: Observe, login: string, heading: string) {
  const context = await browser.newContext({ baseURL: new URL(page.url()).origin })
  const other = await context.newPage()
  observe(other)
  await signIn(other, login, heading)
  return other
}

const selected = (page: Page) => page.getByRole('region', { name: 'Selected incident', exact: true })
const requestCard = (page: Page, id: string) => page.getByRole('article', { name: `Request for incident #${episode(id)}`, exact: true })

async function createIncident(page: Page, location = ORIGIN): Promise<string> {
  await page.getByRole('button', { name: 'New Incident', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'New Incident' })
  await expect(dialog.getByLabel('Assigned crew')).not.toHaveValue('')
  await dialog.getByLabel('Location', { exact: true }).fill(location)
  const response = await clickForResponse(page, dialog.getByRole('button', { name: 'Create Incident' }), 'POST', '/incidents', 201)
  const { id } = await response.json() as { id: string }
  await expect(page.getByRole('article', { name: `Incident #${episode(id)}`, exact: true })).toBeVisible()
  await expect(selected(page)).toBeVisible()
  return id
}

async function intake(page: Page, id: string) {
  await selected(page).getByRole('button', { name: 'Confirm Intake' }).click()
  const dialog = page.getByRole('dialog', { name: 'Confirm Intake' })
  await dialog.getByLabel('Clinical pathway').selectOption('STEMI_SUSPECTED')
  await dialog.getByLabel('Acuity').selectOption('RED')
  const response = await clickForResponse(page, dialog.getByRole('button', { name: 'Save Intake' }), 'POST', `/incidents/${id}/intake`, 200)
  expect((await response.json()).state_version).toBeGreaterThan(1)
  await expect(selected(page).getByText('Intake confirmed', { exact: true })).toBeVisible()
}

interface RankResult {
  rank_snapshot_id: string
  ranked: { facility_id: string; facility_name: string; travel_minutes: number; route_source: string }[]
}

async function rank(page: Page, id: string): Promise<RankResult> {
  const response = await clickForResponse(page, selected(page).getByRole('button', { name: 'Rank Hospitals' }), 'POST', `/incidents/${id}/rank`, 201)
  await expect(page.getByRole('dialog', { name: 'Confirm Destination' })).toBeVisible()
  return await response.json()
}

async function destination(page: Page, id: string, facility: string) {
  const dialog = page.getByRole('dialog', { name: 'Confirm Destination' })
  await expect(dialog.getByRole('option', { name: facility, exact: true })).toHaveCount(1)
  await dialog.getByLabel('Destination hospital').selectOption({ label: facility })
  const response = await clickForResponse(page, dialog.getByRole('button', { name: 'Confirm Destination' }), 'POST', `/incidents/${id}/destination`, 200)
  expect((await response.json()).destination_revision).toBeGreaterThan(0)
  await expect(selected(page).getByText(`Destination · ${facility}`, { exact: true })).toBeVisible()
}

async function selectedRequest(page: Page, facility: string) {
  const id = await createIncident(page)
  await intake(page, id)
  const ranking = await rank(page, id)
  const row = ranking.ranked.find((entry) => entry.facility_name === facility)
  expect(row, `ranked fixture ${facility}`).toBeDefined()
  const rankingDialog = page.getByRole('dialog', { name: 'Confirm Destination' })
  const rankedItem = rankingDialog.getByRole('listitem').filter({ hasText: facility })
  await expect(rankedItem.getByText(new RegExp(`ETA ${row!.travel_minutes} min`))).toBeVisible()
  expect(row!.route_source.toLowerCase()).toContain('fixture')
  await destination(page, id, facility)
  await clickForResponse(page, selected(page).getByRole('button', { name: 'Start Transport' }), 'POST', `/incidents/${id}/en-route`, 200)
  await selected(page).getByRole('button', { name: 'Send Hospital Request' }).click()
  const dialog = page.getByRole('dialog', { name: 'Send Hospital Request' })
  await expect(dialog.getByText(facility, { exact: true })).toBeVisible()
  const response = await clickForResponse(page, dialog.getByRole('button', { name: 'Send Request' }), 'POST', `/incidents/${id}/requests`, 201)
  const request = await response.json()
  expect(request.state).toBe('PENDING')
  expect(request.facility_id).toBe(row!.facility_id)
  expect(Date.parse(request.expires_at) - Date.parse(request.created_at)).toBeCloseTo(60_000, -3)
  return { id, request, row: row!, ranking }
}

async function snapshot(page: Page, id: string) {
  const response = await page.request.get(`${API}/incidents/${id}/snapshot`)
  expect(response.status(), `Snapshot for incident #${episode(id)}`).toBe(200)
  return await response.json()
}

async function cancelIfOpen(page: Page, id: string | undefined) {
  if (!id) return
  const response = await page.request.get(`${API}/incidents/${id}`)
  expect(response.status(), 'Read created incident for test cleanup').toBe(200)
  const incident = await response.json()
  if (incident.state === 'HANDED_OVER' || incident.state === 'CANCELLED') return
  const csrf = (await page.context().cookies()).find((cookie) => cookie.name === 'pranaroute_csrf')
  expect(csrf).toBeDefined()
  const cancelled = await page.request.post(`${API}/incidents/${id}/cancel`, {
    data: { expected_state_version: incident.state_version, reason: 'SYNTHETIC_TEST_CLEANUP' },
    headers: { 'X-CSRF-Token': csrf!.value, 'Idempotency-Key': crypto.randomUUID() },
  })
  expect(cancelled.status(), 'Close the scenario and release any test hold').toBe(200)
}

async function saveVitals(page: Page, id: string) {
  await selected(page).getByRole('button', { name: 'Record Synthetic Vitals' }).click()
  const dialog = page.getByRole('dialog', { name: 'Record Synthetic Vitals' })
  await dialog.getByLabel('Heart rate (bpm)', { exact: true }).fill('82')
  await dialog.getByLabel('Oxygen saturation (%)', { exact: true }).fill('97')
  await clickForResponse(page, dialog.getByRole('button', { name: 'Save Vitals' }), 'POST', `/incidents/${id}/vitals`, 200)
}

for (const [login, route, heading] of [
  ['crew1', '/crew', 'Crew Dashboard'],
  ['crew2', '/crew', 'Crew Dashboard'],
  ['dispatch1', '/dispatch', 'Dispatch Dashboard'],
  ['hospital1', '/hospital', 'Hospital Dashboard'],
  ['hospital2', '/hospital', 'Hospital Dashboard'],
  ['admin', '/admin', 'Admin Dashboard'],
]) {
  test(`${login} renders an authenticated role dashboard and rehydrates its deep link`, async ({ page, context }) => {
    await signIn(page, login, heading)
    await expect(page).toHaveURL(new RegExp(`${route}$`))
    const session = (await context.cookies()).find((cookie) => cookie.name === 'pranaroute_session')
    expect(session?.httpOnly).toBe(true)
    expect(session?.sameSite).toBe('Lax')
    expect(await page.evaluate(() => Object.keys(localStorage).some((key) => key === 'pranaroute-auth'))).toBe(false)
    await page.reload()
    await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible()
    const sidebar = await page.getByRole('complementary', { name: 'Main navigation' }).boundingBox()
    const main = await page.getByRole('main').boundingBox()
    expect(sidebar && main && sidebar.x + sidebar.width <= main.x).toBeTruthy()
  })
}

test('mobile navigation opens and closes without blocking incident creation', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await signIn(page, 'crew1', 'Crew Dashboard')
  const nav = page.getByRole('complementary', { name: 'Main navigation' })
  await expect(nav).toBeHidden()
  await page.getByRole('button', { name: 'Open menu' }).click()
  await expect(nav).toBeVisible()
  await nav.getByRole('button', { name: 'Close menu' }).click()
  await expect(nav).toBeHidden()
  await createIncident(page)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('cookie session rejects a missing CSRF token and logout clears the session', async ({ page, context }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const me = await (await page.request.get(`${API}/auth/me`)).json()
  const response = await page.request.post(`${API}/incidents`, {
    data: { crew_id: me.crew_id, location_ref: ORIGIN }, headers: { 'Idempotency-Key': crypto.randomUUID() },
  })
  expect(response.status()).toBe(403)
  expect(JSON.stringify(await response.json())).toMatch(/CSRF/i)
  await createIncident(page)
  await page.getByRole('button', { name: 'Account menu' }).click()
  await clickForResponse(page, page.getByRole('button', { name: 'Sign out' }), 'POST', '/auth/logout', 200)
  await expect(page.getByRole('button', { name: 'Sign In', exact: true })).toBeVisible()
  expect((await context.cookies()).some(({ name }) => name === 'pranaroute_session')).toBe(false)
  expect((await page.request.get(`${API}/auth/me`)).status()).toBe(401)
})

test('D-013 preserves the incident form when the real API is unreachable', async ({ page, context }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const before = await (await page.request.get(`${API}/incidents`)).json()
  await page.getByRole('button', { name: 'New Incident', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'New Incident' })
  await dialog.getByLabel('Location', { exact: true }).fill(ORIGIN)
  await context.setOffline(true)
  await dialog.getByRole('button', { name: 'Create Incident' }).click()
  await expect(dialog.getByRole('alert')).toBeVisible()
  await expect(dialog.getByLabel('Location', { exact: true })).toHaveValue(ORIGIN)
  await context.setOffline(false)
  const after = await (await page.request.get(`${API}/incidents`)).json()
  expect(after.map((row: { id: string }) => row.id)).toEqual(before.map((row: { id: string }) => row.id))
})

test('T01/T13 displays explicit unavailable fallback for an unrecognized fixture route', async ({ page }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const id = await createIncident(page, 'Synthetic origin without routes')
  await intake(page, id)
  const ranking = await rank(page, id)
  expect(ranking.ranked).toHaveLength(0)
  const dialog = page.getByRole('dialog', { name: 'Confirm Destination' })
  await expect(dialog.getByText(/No verified destination/)).toBeVisible()
  await expect(dialog.getByRole('combobox', { name: 'Destination hospital' })).toHaveCount(0)
  expect((await snapshot(page, id)).incident.destination_facility_id).toBeNull()
})

test('T14 records intake, ranking, hospital acceptance, vitals, arrival and counted handover', async ({ page, browser, observe }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const hospital = await asRole(browser, page, observe, 'hospital1', 'Hospital Dashboard')
  const outside = await asRole(browser, page, observe, 'hospital2', 'Hospital Dashboard')
  const dispatch = await asRole(browser, page, observe, 'dispatch1', 'Dispatch Dashboard')
  const admin = await asRole(browser, page, observe, 'admin', 'Admin Dashboard')
  let cleanupId: string | undefined
  try {
    const beforeAudit = (await (await admin.request.get(`${API}/simulation/evidence`)).json()).audit_count as number
    const { id, request, row } = await selectedRequest(page, CENTRAL)
    cleanupId = id
    await expect(requestCard(outside, id)).toHaveCount(0)
    expect((await outside.request.get(`${API}/incidents/${id}/snapshot`)).status()).toBe(403)
    const dispatchCard = dispatch.getByRole('article', { name: `Incident #${episode(id)}`, exact: true })
    await dispatchCard.getByRole('button').click()
    await expect(dispatch.getByRole('figure', { name: 'Synthetic transport schematic' })).toContainText(CENTRAL)
    const acceptance = await clickForResponse(hospital, requestCard(hospital, id).getByRole('button', { name: 'Accept Request' }), 'POST', `/incidents/requests/${request.id}/accept`, 200)
    const accepted = await acceptance.json()
    expect(accepted.request_id).toBe(request.id)
    const coordinated = await snapshot(page, id)
    expect(coordinated.requests.find((entry: { id: string }) => entry.id === request.id).state).toBe('ACCEPTED_HELD')
    const hold = coordinated.active_hold
    expect(hold.id).toBe(accepted.hold_id)
    expect(hold.request_id).toBe(request.id)
    const expectedWindow = Math.min(3600, Math.max(1200, row.travel_minutes * 60 + 600))
    expect(Date.parse(hold.expires_at) - Date.parse(hold.created_at)).toBeCloseTo(expectedWindow * 1000, -3)
    await expect(selected(page).getByText('Active resource hold', { exact: true })).toBeVisible()
    await saveVitals(page, id)
    const preAlert = hospital.getByRole('region', { name: 'Synthetic pre-alert' })
    await expect(preAlert).toContainText('heart rate · 82')

    await selected(page).getByRole('button', { name: 'Confirm Arrival' }).click()
    const arrival = page.getByRole('dialog', { name: 'Confirm Arrival' })
    await clickForResponse(page, arrival.getByRole('button', { name: 'Record Arrival' }), 'POST', `/incidents/${id}/arrive`, 200)
    await expect(hospital.getByText('Crew arrival recorded', { exact: true })).toBeVisible()

    const capacity = hospital.getByRole('region', { name: 'Resource availability' })
    const before = Number((await capacity.getByText(/Cath lab slots · \d+ free/).textContent())?.match(/\d+/)?.[0])
    expect(Number.isFinite(before)).toBe(true)
    await hospital.getByRole('button', { name: 'Hospital Handover', exact: true }).click()
    const handover = hospital.getByRole('dialog', { name: 'Hospital Handover' })
    await clickForResponse(hospital, handover.getByRole('button', { name: 'Confirm Handover' }), 'POST', `/incidents/${id}/handover`, 200)
    await expect(capacity.getByText(`Cath lab slots · ${before - 1} free`, { exact: true })).toBeVisible()
    await expect(selected(page).getByText('Hospital completed handover', { exact: true })).toBeVisible()
    const final = await snapshot(page, id)
    expect(final.incident.state).toBe('HANDED_OVER')
    expect(final.active_hold).toBeNull()
    const sequences: number[] = final.events.map((event: { sequence: number }) => event.sequence)
    expect(sequences).toEqual(Array.from({ length: sequences.length }, (_, index) => index + 1))
    expect(final.next_sequence).toBe(sequences.length + 1)
    expect(JSON.stringify(final.events)).not.toContain('heart_rate')
    await admin.getByRole('button', { name: 'Refresh Evidence' }).click()
    const audit = admin.getByRole('region', { name: 'Audit evidence' })
    await expect(audit.getByText('incident.handed_over', { exact: true })).toBeVisible()
    await expect(audit.getByText(`${beforeAudit + 1} persisted audit records`, { exact: true })).toBeVisible()
    await page.reload()
    await page.getByRole('article', { name: `Incident #${episode(id)}`, exact: true }).getByRole('button').click()
    await expect(selected(page).getByText('Hospital completed handover', { exact: true })).toBeVisible()
  } finally {
    await cancelIfOpen(page, cleanupId)
    await Promise.all([hospital, outside, dispatch, admin].map((other) => other.context().close()))
  }
})

test('T05 capacity conflict is visible and does not confirm a second hold', async ({ page, browser, observe }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const hospital = await asRole(browser, page, observe, 'hospital2', 'Hospital Dashboard')
  const crew2 = await asRole(browser, page, observe, 'crew2', 'Crew Dashboard')
  let firstId: string | undefined
  let secondId: string | undefined
  try {
    const first = await selectedRequest(page, METRO)
    firstId = first.id
    const second = await selectedRequest(crew2, METRO)
    secondId = second.id
    await clickForResponse(hospital, requestCard(hospital, first.id).getByRole('button', { name: 'Accept Request' }), 'POST', `/incidents/requests/${first.request.id}/accept`, 200)
    await clickForResponse(hospital, requestCard(hospital, second.id).getByRole('button', { name: 'Accept Request' }), 'POST', `/incidents/requests/${second.request.id}/accept`, 409)
    await expect(hospital.getByRole('alert').filter({ hasText: /capacity|bundle/i })).toBeVisible()
    expect((await snapshot(crew2, second.id)).active_hold).toBeNull()
    await expect(selected(crew2).getByText('No active resource hold shown.', { exact: true })).toBeVisible()
    await expect(selected(page).getByText('Active resource hold', { exact: true })).toBeVisible()
    await selected(page).getByRole('button', { name: 'Release Hold' }).click()
    await expect(selected(page).getByText('No active resource hold shown.', { exact: true })).toBeVisible()
  } finally {
    await Promise.all([cancelIfOpen(page, firstId), cancelIfOpen(crew2, secondId)])
    await Promise.all([hospital, crew2].map((other) => other.context().close()))
  }
})

test('T09 rejection opens a conditional alternate and only the crew can convert it to a hold', async ({ page, browser, observe }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const hospital = await asRole(browser, page, observe, 'hospital1', 'Hospital Dashboard')
  const { id, request, row, ranking } = await selectedRequest(page, CENTRAL)
  await requestCard(hospital, id).getByRole('button', { name: 'Decline Request' }).click()
  const decline = hospital.getByRole('dialog', { name: 'Decline Hospital Request' })
  await decline.getByLabel('Rejection reason').selectOption('CAPACITY_UNAVAILABLE')
  await clickForResponse(hospital, decline.getByRole('button', { name: 'Confirm Decline' }), 'POST', `/incidents/requests/${request.id}/reject`, 200)
  const interim = await snapshot(page, id)
  expect(interim.incident.destination_facility_id).toBe(row.facility_id)
  expect(interim.active_hold).toBeNull()
  expect(interim.requests.find((entry: { id: string }) => entry.id === request.id).state).toBe('REJECTED')
  const alternate = interim.requests.find((entry: { kind: string }) => entry.kind === 'ALTERNATE')
  expect(alternate.state).toBe('PENDING')
  const alternateFacility = ranking.ranked.find((entry) => entry.facility_id === alternate.facility_id)
  expect(alternateFacility).toBeDefined()
  const all = await (await page.request.get(`${API}/hospitals`)).json() as { id: string; fixture_key: string }[]
  const fixture = all.find((entry) => entry.id === alternate.facility_id)
  expect(fixture).toBeDefined()
  const login = 'hospital' + Number(fixture!.fixture_key.split('_')[1])
  const receiving = await asRole(browser, page, observe, login, 'Hospital Dashboard')
  try {
    expect((await receiving.request.get(`${API}/incidents/${id}/pre-alert`)).status()).toBe(403)
    await clickForResponse(receiving, requestCard(receiving, id).getByRole('button', { name: 'Accept Conditional Offer' }),
      'POST', `/incidents/requests/${alternate.id}/accept-alternate-hospital`, 200)
    const conditional = await snapshot(page, id)
    expect(conditional.incident.destination_facility_id).toBe(row.facility_id)
    expect(conditional.active_hold).toBeNull()
    await clickForResponse(page, selected(page).getByRole('button', { name: 'Confirm Alternate Destination' }),
      'POST', `/incidents/requests/${alternate.id}/accept-alternate`, 200)
    const converted = await snapshot(page, id)
    expect(converted.incident.destination_facility_id).toBe(alternate.facility_id)
    expect(converted.active_hold.facility_id).toBe(alternate.facility_id)
    await selected(page).getByRole('button', { name: 'Release Hold' }).click()
    await expect(selected(page).getByText('No active resource hold shown.', { exact: true })).toBeVisible()
  } finally {
    await cancelIfOpen(page, id)
    await Promise.all([hospital.context().close(), receiving.context().close()])
  }
})

test('T10 crew safety diversion proceeds without a hold', async ({ page }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const { id, request, row } = await selectedRequest(page, CENTRAL)
  await selected(page).getByRole('button', { name: 'Safety Diversion', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Safety Diversion' })
  await dialog.getByLabel('New destination').selectOption({ label: METRO })
  await clickForResponse(page, dialog.getByRole('button', { name: 'Confirm Safety Diversion' }), 'POST', `/incidents/${id}/diversion`, 200)
  const diverted = await snapshot(page, id)
  expect(diverted.incident.state).toBe('EN_ROUTE')
  expect(diverted.incident.destination_facility_id).not.toBe(row.facility_id)
  expect(diverted.incident.destination_revision).toBeGreaterThan(request.destination_revision)
  expect(diverted.active_hold).toBeNull()
  expect(diverted.requests.find((entry: { id: string }) => entry.id === request.id).state).toBe('CANCELLED')
  await expect(selected(page).getByText(`Destination · ${METRO}`, { exact: true })).toBeVisible()
})

test('T11 loses live hold verification while offline and recovers from the authoritative snapshot', async ({ page, context, browser, observe }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const hospital = await asRole(browser, page, observe, 'hospital4', 'Hospital Dashboard')
  let cleanupId: string | undefined
  const received: { type: string; incident_id?: string; sequence?: number }[] = []
  page.on('websocket', (socket) => {
    socket.on('framereceived', ({ payload }) => received.push(JSON.parse(payload.toString())))
  })
  try {
    const { id, request } = await selectedRequest(page, FORTIS)
    cleanupId = id
    await expect(page.getByText('WebSocket connected', { exact: true })).toBeVisible()
    await clickForResponse(hospital, requestCard(hospital, id).getByRole('button', { name: 'Accept Request' }), 'POST', `/incidents/requests/${request.id}/accept`, 200)
    await expect(selected(page).getByText('Active resource hold', { exact: true })).toBeVisible()
    await expect.poll(() => received.some((event) => event.type === 'event' && event.incident_id === id && Number.isInteger(event.sequence))).toBe(true)

    await context.setOffline(true)
    await expect(selected(page).getByText('Last known hold · verification unavailable', { exact: true })).toBeVisible()
    await expect(selected(page).getByText('Active resource hold', { exact: true })).toHaveCount(0)
    await expect(page.getByText('Disconnected', { exact: true })).toBeVisible()
    const hold = hospital.getByRole('region', { name: 'Receiving details' })
    await hold.getByRole('button', { name: 'Release Hold' }).click()
    await expect(hold.getByText('No active resource hold shown.', { exact: true })).toBeVisible()

    const recovered = actionResponse(page, 'GET', `/incidents/${id}/snapshot`)
    await context.setOffline(false)
    expect((await recovered).status()).toBe(200)
    await expect(page.getByText('WebSocket connected', { exact: true })).toBeVisible()
    await expect(selected(page).getByText('Resource hold released', { exact: true })).toBeVisible()
    await expect(selected(page).getByText('No active resource hold shown.', { exact: true })).toBeVisible()
    expect((await snapshot(page, id)).active_hold).toBeNull()
    expect(received.filter((event) => event.type === 'connected' && event.incident_id === id).length).toBeGreaterThanOrEqual(2)
  } finally {
    await context.setOffline(false)
    await cancelIfOpen(page, cleanupId)
    await hospital.context().close()
  }
})

test('T09 server timeout opens an alternate while the selected destination stays in place', async ({ page }) => {
  test.setTimeout(90000)
  await signIn(page, 'crew1', 'Crew Dashboard')
  const { id, request, row } = await selectedRequest(page, CENTRAL)
  await expect(selected(page).getByText(/Request timed out/, { exact: false })).toBeVisible({ timeout: 70000 })
  const after = await snapshot(page, id)
  expect(after.incident.destination_facility_id).toBe(row.facility_id)
  expect(after.incident.destination_revision).toBe(request.destination_revision)
  expect(after.active_hold).toBeNull()
  expect(after.requests.find((entry: { id: string }) => entry.id === request.id).state).toBe('TIMED_OUT')
  expect(after.requests.some((entry: { kind: string; state: string }) => entry.kind === 'ALTERNATE' && entry.state === 'PENDING')).toBe(true)
})

test('T11 polls the real backend when browser WebSocket transport is unavailable', async ({ page, browser, observe }) => {
  await page.routeWebSocket('**/api/v1/incidents/ws/*', (socket) => socket.close({ code: 1011, reason: 'Transport interruption' }))
  await signIn(page, 'crew1', 'Crew Dashboard')
  const id = await createIncident(page)
  await expect(page.getByText('Snapshot polling', { exact: true })).toBeVisible()
  await intake(page, id)
  const crew = await asRole(browser, page, observe, 'crew1', 'Crew Dashboard')
  try {
    await crew.getByRole('article', { name: `Incident #${episode(id)}`, exact: true }).getByRole('button').click()
    await clickForResponse(crew, selected(crew).getByRole('button', { name: 'Start Transport' }),
      'POST', `/incidents/${id}/en-route`, 200)
    await expect(selected(page).getByText('Transport started', { exact: true })).toBeVisible()
    expect((await snapshot(page, id)).incident.state).toBe('EN_ROUTE')
  } finally {
    await crew.context().close()
  }
})

test('admin can inspect scenario walkthroughs and evidence without exposing incident data', async ({ page, browser, observe }) => {
  await signIn(page, 'admin', 'Admin Dashboard')
  const panel = page.getByRole('region', { name: 'Scenario selection' })
  await panel.getByLabel('Choose a demo walkthrough').selectOption('timeout')
  await expect(panel.getByText(/unanswered for 60 seconds/)).toBeVisible()
  const evidence = await (await page.request.get(`${API}/simulation/evidence`)).json()
  expect(evidence.demo_mode).toBe(true)
  expect(evidence.facility_count).toBe(8)
  expect(JSON.stringify(evidence)).not.toMatch(/heart_rate|spo2|systolic_bp|diastolic_bp|incident_id|location_ref/i)
  for (const row of evidence.event_counts as Record<string, unknown>[]) {
    expect(Object.keys(row).sort()).toEqual(['count', 'event_type'])
  }
  const crew = await asRole(browser, page, observe, 'crew1', 'Crew Dashboard')
  try {
    expect((await crew.request.get(`${API}/simulation/evidence`)).status()).toBe(403)
  } finally {
    await crew.context().close()
  }
})

test('T01/T03 displays ranking ETT breakdown and excludes unsuitable facilities', async ({ page }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  let cleanupId: string | undefined
  try {
    const id = await createIncident(page)
    cleanupId = id
    await intake(page, id)
    await rank(page, id)
    const dialog = page.getByRole('dialog', { name: 'Confirm Destination' })
    const card = dialog.getByRole('listitem').filter({ hasText: CENTRAL })
    await expect(card.getByText(/Door 3 min · Success 14 min · Failure unresolved/)).toBeVisible()
    await dialog.getByText(/Excluded or unavailable facilities/).click()
    await expect(dialog.getByText(/Kokilaben Hospital/)).toBeVisible()
    await expect(dialog.getByText(/Lilavati Hospital/)).toBeVisible()
  } finally {
    await cancelIfOpen(page, cleanupId)
  }
})

test('T07 capacity drop flags an active hold at risk across hospital and crew views', async ({ page, browser, observe }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const hospital = await asRole(browser, page, observe, 'hospital2', 'Hospital Dashboard')
  const crew2 = await asRole(browser, page, observe, 'crew2', 'Crew Dashboard')
  let cleanupId: string | undefined
  try {
    const { id, request } = await selectedRequest(page, METRO)
    cleanupId = id
    await clickForResponse(hospital, requestCard(hospital, id).getByRole('button', { name: 'Accept Request' }), 'POST', `/incidents/requests/${request.id}/accept`, 200)
    await expect(selected(page).getByText('Active resource hold', { exact: true })).toBeVisible()

    const availability = hospital.getByRole('region', { name: 'Resource availability' })
    await availability.getByRole('button', { name: 'Report Cath lab slots' }).click()
    const reportDialog = hospital.getByRole('dialog', { name: 'Report Synthetic Capacity' })
    await reportDialog.getByLabel('Staffed free units').fill('0')
    await clickForResponse(hospital, reportDialog.getByRole('button', { name: 'Save Capacity Report' }), 'POST', `/hospitals/${request.facility_id}/readiness`, 200)

    await expect(hospital.getByRole('region', { name: 'Receiving details' }).getByText('Active hold at risk', { exact: true })).toBeVisible()
    await expect(selected(page).getByText('Active hold at risk', { exact: true })).toBeVisible()
    await expect(crew2.getByRole('heading', { name: 'Crew Dashboard', exact: true })).toBeVisible()

    // Restore Metro's synthetic capacity so later scenarios stay isolated.
    await availability.getByRole('button', { name: 'Report Cath lab slots' }).click()
    const restoreDialog = hospital.getByRole('dialog', { name: 'Report Synthetic Capacity' })
    await restoreDialog.getByLabel('Staffed free units').fill('1')
    await clickForResponse(hospital, restoreDialog.getByRole('button', { name: 'Save Capacity Report' }), 'POST', `/hospitals/${request.facility_id}/readiness`, 200)
  } finally {
    await cancelIfOpen(page, cleanupId)
    await Promise.all([hospital.context().close(), crew2.context().close()])
  }
})

test('T08 hospital hold renewal updates expiry and unheld handover records UNRECONCILED', async ({ page, browser, observe }) => {
  await signIn(page, 'crew1', 'Crew Dashboard')
  const hospital = await asRole(browser, page, observe, 'hospital1', 'Hospital Dashboard')
  let cleanupId: string | undefined
  try {
    const { id, request } = await selectedRequest(page, CENTRAL)
    cleanupId = id
    await clickForResponse(hospital, requestCard(hospital, id).getByRole('button', { name: 'Accept Request' }), 'POST', `/incidents/requests/${request.id}/accept`, 200)
    const receiving = hospital.getByRole('region', { name: 'Receiving details' })
    await expect(receiving.getByText('Active resource hold', { exact: true })).toBeVisible()
    await expect(selected(page).getByText('Active resource hold', { exact: true })).toBeVisible()

    const holdId = (await snapshot(page, id)).active_hold.id as string
    await receiving.getByRole('button', { name: 'Renew Hold' }).click()
    const renewDialog = hospital.getByRole('dialog', { name: 'Renew Hold' })
    await renewDialog.getByLabel('Updated ETA in minutes').fill('40')
    const renewed = await clickForResponse(hospital, renewDialog.getByRole('button', { name: 'Confirm Renewal' }), 'POST', `/holds/${holdId}/renew`, 200)
    const renewedHold = await renewed.json()
    expect(Date.parse(renewedHold.expires_at) - Date.parse(renewedHold.created_at)).toBeGreaterThanOrEqual(2900_000)

    await clickForResponse(hospital, receiving.getByRole('button', { name: 'Release Hold' }), 'POST', `/holds/${renewedHold.id}/release`, 200)
    await expect(receiving.getByText('No active resource hold shown.', { exact: true })).toBeVisible()
    await expect(selected(page).getByText('No active resource hold shown.', { exact: true })).toBeVisible()

    await selected(page).getByRole('button', { name: 'Confirm Arrival' }).click()
    await clickForResponse(page, page.getByRole('dialog', { name: 'Confirm Arrival' }).getByRole('button', { name: 'Record Arrival' }), 'POST', `/incidents/${id}/arrive`, 200)
    await expect(receiving.getByText('Crew arrival recorded', { exact: true })).toBeVisible()

    const capacity = hospital.getByRole('region', { name: 'Resource availability' })
    const before = Number((await capacity.getByText(/Cath lab slots · \d+ free/).textContent())?.match(/\d+/)?.[0])
    await hospital.getByRole('button', { name: 'Hospital Handover', exact: true }).click()
    await clickForResponse(hospital, hospital.getByRole('dialog', { name: 'Hospital Handover' }).getByRole('button', { name: 'Confirm Handover' }), 'POST', `/incidents/${id}/handover`, 200)

    await expect(receiving.getByText('Handover recorded; resource accounting needs review.', { exact: true })).toBeVisible()
    await expect(capacity.getByText(`Cath lab slots · ${before} free`, { exact: true })).toBeVisible()
    expect((await snapshot(page, id)).incident.handover_accounting_status).toBe('UNRECONCILED')
  } finally {
    await cancelIfOpen(page, cleanupId)
    await hospital.context().close()
  }
})

test('T12 and dispatch workflow enforce role routes and surface coordination alerts', async ({ page, browser, observe }) => {
  await signIn(page, 'dispatch1', 'Dispatch Dashboard')
  await page.getByRole('button', { name: 'New Draft Incident' }).click()
  const draftDialog = page.getByRole('dialog', { name: 'New Draft Incident' })
  await draftDialog.getByLabel('Assigned crew').selectOption({ label: 'Ambulance 101' })
  await draftDialog.getByLabel('Location', { exact: true }).fill(ORIGIN)
  const created = await clickForResponse(page, draftDialog.getByRole('button', { name: 'Create Draft Incident' }), 'POST', '/incidents', 201)
  const { id } = await created.json() as { id: string }

  const crew = await asRole(browser, page, observe, 'crew1', 'Crew Dashboard')
  try {
    await crew.goto('/admin')
    await expect(crew.getByText('Unauthorized', { exact: true })).toBeVisible()
    await crew.goto('/crew')
    await crew.getByRole('article', { name: `Incident #${episode(id)}`, exact: true }).getByRole('button').click()
    await intake(crew, id)
    await rank(crew, id)
    await destination(crew, id, CENTRAL)
    await clickForResponse(crew, selected(crew).getByRole('button', { name: 'Start Transport' }), 'POST', `/incidents/${id}/en-route`, 200)
    await selected(crew).getByRole('button', { name: 'Safety Diversion', exact: true }).click()
    const divertDialog = crew.getByRole('dialog', { name: 'Safety Diversion' })
    await divertDialog.getByLabel('New destination').selectOption({ label: METRO })
    await clickForResponse(crew, divertDialog.getByRole('button', { name: 'Confirm Safety Diversion' }), 'POST', `/incidents/${id}/diversion`, 200)

    await expect(page.getByRole('alert', { name: 'Coordination alerts' })).toContainText('Crew safety diversion recorded')
  } finally {
    await cancelIfOpen(page, id)
    await crew.context().close()
  }
})
