import { test as base, expect, type Browser, type Locator, type Page, type Response } from '@playwright/test'

const API = '/api/v1'
const ORIGIN = 'Andheri Station, Mumbai'
const CENTRAL = 'City Cardiac Center'
const episode = (id: string) => id.slice(0, 8)

type Observe = (page: Page) => void

const test = base.extend<{ observe: Observe }>({
  observe: [async ({ page }, use, testInfo) => {
    const entries: string[] = []
    const observe = (target: Page) => {
      target.on('pageerror', (err) => entries.push(`pageerror: ${err.message}`))
      target.on('requestfailed', (req) => entries.push(`requestfailed: ${req.method()} ${new URL(req.url()).pathname}`))
      target.on('response', (res) => {
        if (res.status() >= 500) entries.push(`http500: ${res.status()} ${res.request().method()} ${new URL(res.url()).pathname}`)
      })
    }
    observe(page)
    await use(observe)
    if (testInfo.status !== testInfo.expectedStatus) {
      await testInfo.attach('public-demo-diagnostics', {
        body: entries.join('\n') || 'no runtime errors captured',
        contentType: 'text/plain',
      })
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

const selected = (page: Page) => page.getByRole('region', { name: 'Selected incident', exact: true })
const requestCard = (page: Page, id: string) => page.getByRole('article', { name: `Request for incident #${episode(id)}`, exact: true })

async function startPublicDemoRole(
  browser: Browser,
  observe: Observe,
  baseURL: string,
  options: {
    roleName: 'Crew' | 'Hospital' | 'Dispatcher'
    heading: string
    workspaceCode?: string
    crewLabel?: string
    facilityLabel?: string
  },
) {
  const context = await browser.newContext({ baseURL })
  const page = await context.newPage()
  observe(page)
  await page.goto('/login')

  const demoSection = page.getByRole('region', { name: 'Public interactive demo' })
  await expect(demoSection.getByRole('group', { name: 'Choose demo role' })).not.toContainText(/\bAdmin\b/)
  await expect(demoSection.getByRole('button', { name: /admin/i })).toHaveCount(0)

  if (options.workspaceCode) {
    await demoSection.getByRole('button', { name: 'Join Shared Workspace' }).click()
    await demoSection.getByLabel('Shared workspace code').fill(options.workspaceCode)
  } else {
    await demoSection.getByRole('button', { name: 'Start New Workspace' }).click()
  }

  await demoSection.getByRole('button', { name: new RegExp(`^${options.roleName}\\b`, 'i') }).click()

  if (options.roleName === 'Crew' && options.crewLabel) {
    await demoSection.getByLabel('Ambulance unit').selectOption({ label: options.crewLabel })
  }
  if (options.roleName === 'Hospital' && options.facilityLabel) {
    await demoSection.getByLabel('Hospital facility').selectOption({ label: options.facilityLabel })
  }

  const buttonName = options.workspaceCode ? 'Join Demo Workspace' : 'Start Public Demo'
  const demoResp = await clickForResponse(page, demoSection.getByRole('button', { name: buttonName }), 'POST', '/auth/demo', 200)
  const demoData = await demoResp.json()
  expect(demoData.user.is_public_demo).toBe(true)
  expect(demoData.user.workspace_code).toBeTruthy()
  await expect(page.getByRole('heading', { name: options.heading, exact: true })).toBeVisible()
  await expect(page.locator('.demo-banner').getByText('SYNTHETIC DEMO MODE', { exact: true })).toBeVisible()

  return { page, context, user: demoData.user as { workspace_id: string; workspace_code: string } }
}

test('public visitors coordinate in a shared workspace while unrelated visitors remain isolated and admin is denied', async ({ page, browser, observe }) => {
  await page.goto('/login')
  const origin = new URL(page.url()).origin

  // 1. Visitor 1 starts a new isolated demo workspace as Crew without entering any password.
  const crewSession = await startPublicDemoRole(browser, observe, origin, {
    roleName: 'Crew',
    heading: 'Crew Dashboard',
    crewLabel: 'Ambulance 101',
  })
  const workspaceCode = crewSession.user.workspace_code

  const hospitalSession = await startPublicDemoRole(browser, observe, origin, {
    roleName: 'Hospital',
    heading: 'Hospital Dashboard',
    workspaceCode: workspaceCode.replace(/-/g, '').toLowerCase(),
    facilityLabel: CENTRAL,
  })

  const sharedDispatch = await startPublicDemoRole(browser, observe, origin, {
    roleName: 'Dispatcher',
    heading: 'Dispatch Dashboard',
    workspaceCode,
  })

  const unrelatedVisitor = await startPublicDemoRole(browser, observe, origin, {
    roleName: 'Dispatcher',
    heading: 'Dispatch Dashboard',
  })

  let cleanupIncidentId: string | undefined
  let handedOver = false

  try {
    expect(hospitalSession.user.workspace_id).toBe(crewSession.user.workspace_id)
    expect(sharedDispatch.user.workspace_id).toBe(crewSession.user.workspace_id)
    expect(unrelatedVisitor.user.workspace_id).not.toBe(crewSession.user.workspace_id)

    await expect(crewSession.page.getByTestId('workspace-code')).toHaveText(workspaceCode)
    await expect(hospitalSession.page.getByTestId('workspace-code')).toHaveText(workspaceCode)
    await expect(sharedDispatch.page.getByTestId('workspace-code')).toHaveText(workspaceCode)

    const sessionCookie = (await crewSession.context.cookies()).find((c) => c.name === 'pranaroute_session')
    expect(sessionCookie?.httpOnly).toBe(true)
    expect(sessionCookie?.sameSite).toBe('Lax')

    // Public demo session cannot access Admin route or simulation APIs.
    await sharedDispatch.page.goto('/admin')
    await expect(sharedDispatch.page.getByText('Unauthorized', { exact: true })).toBeVisible()
    expect((await sharedDispatch.page.request.get(`${API}/simulation/evidence`)).status()).toBe(403)
    await sharedDispatch.page.goto('/dispatch')
    await expect(sharedDispatch.page.getByRole('heading', { name: 'Dispatch Dashboard', exact: true })).toBeVisible()

    // Crew in Workspace A creates an incident, runs intake/ranking/destination, moves en route, and sends a request.
    await crewSession.page.getByRole('button', { name: 'New Incident', exact: true }).click()
    const createDialog = crewSession.page.getByRole('dialog', { name: 'New Incident' })
    await createDialog.getByLabel('Location', { exact: true }).fill(ORIGIN)
    const createResp = await clickForResponse(crewSession.page, createDialog.getByRole('button', { name: 'Create Incident' }), 'POST', '/incidents', 201)
    const { id } = await createResp.json() as { id: string }
    cleanupIncidentId = id

    await selected(crewSession.page).getByRole('button', { name: 'Confirm Intake' }).click()
    const intakeDialog = crewSession.page.getByRole('dialog', { name: 'Confirm Intake' })
    await intakeDialog.getByLabel('Clinical pathway').selectOption('STEMI_SUSPECTED')
    await intakeDialog.getByLabel('Acuity').selectOption('RED')
    await clickForResponse(crewSession.page, intakeDialog.getByRole('button', { name: 'Save Intake' }), 'POST', `/incidents/${id}/intake`, 200)

    await clickForResponse(crewSession.page, selected(crewSession.page).getByRole('button', { name: 'Rank Hospitals' }), 'POST', `/incidents/${id}/rank`, 201)
    const destDialog = crewSession.page.getByRole('dialog', { name: 'Confirm Destination' })
    await destDialog.getByLabel('Destination hospital').selectOption({ label: CENTRAL })
    await clickForResponse(crewSession.page, destDialog.getByRole('button', { name: 'Confirm Destination' }), 'POST', `/incidents/${id}/destination`, 200)

    await clickForResponse(crewSession.page, selected(crewSession.page).getByRole('button', { name: 'Start Transport' }), 'POST', `/incidents/${id}/en-route`, 200)
    await selected(crewSession.page).getByRole('button', { name: 'Send Hospital Request' }).click()
    const reqDialog = crewSession.page.getByRole('dialog', { name: 'Send Hospital Request' })
    const reqResp = await clickForResponse(crewSession.page, reqDialog.getByRole('button', { name: 'Send Request' }), 'POST', `/incidents/${id}/requests`, 201)
    const request = await reqResp.json() as { id: string }

    // Hospital in shared Workspace A accepts -> active hold visible in both Crew A and Dispatch A.
    await clickForResponse(hospitalSession.page, requestCard(hospitalSession.page, id).getByRole('button', { name: 'Accept Request' }), 'POST', `/incidents/requests/${request.id}/accept`, 200)
    await expect(selected(crewSession.page).getByText('Active resource hold', { exact: true })).toBeVisible()

    await sharedDispatch.page.getByRole('article', { name: `Incident #${episode(id)}`, exact: true }).getByRole('button').click()
    await expect(sharedDispatch.page.getByRole('region', { name: 'Dispatch incident details' }).getByText('Active resource hold', { exact: true })).toBeVisible()

    // Unrelated visitor in Workspace B cannot see Workspace A incidents or snapshot.
    await unrelatedVisitor.page.getByRole('button', { name: 'Refresh Incidents' }).click()
    await expect(unrelatedVisitor.page.getByText('No active incidents.', { exact: true })).toBeVisible()
    await expect(unrelatedVisitor.page.getByRole('article', { name: `Incident #${episode(id)}`, exact: true })).toHaveCount(0)
    expect((await unrelatedVisitor.page.request.get(`${API}/incidents/${id}/snapshot`)).status()).toBe(403)

    // Complete vitals -> arrival -> handover inside shared Workspace A.
    await selected(crewSession.page).getByRole('button', { name: 'Record Synthetic Vitals' }).click()
    const vitalsDialog = crewSession.page.getByRole('dialog', { name: 'Record Synthetic Vitals' })
    await vitalsDialog.getByLabel('Heart rate (bpm)', { exact: true }).fill('84')
    await vitalsDialog.getByLabel('Oxygen saturation (%)', { exact: true }).fill('96')
    await clickForResponse(crewSession.page, vitalsDialog.getByRole('button', { name: 'Save Vitals' }), 'POST', `/incidents/${id}/vitals`, 200)

    await selected(crewSession.page).getByRole('button', { name: 'Confirm Arrival' }).click()
    await clickForResponse(crewSession.page, crewSession.page.getByRole('dialog', { name: 'Confirm Arrival' }).getByRole('button', { name: 'Record Arrival' }), 'POST', `/incidents/${id}/arrive`, 200)

    await hospitalSession.page.getByRole('button', { name: `Open Incident #${episode(id)}` }).click()
    const receiving = hospitalSession.page.getByRole('region', { name: 'Receiving details' })
    await expect(receiving.getByText('Crew arrival recorded', { exact: true })).toBeVisible()
    await hospitalSession.page.getByRole('button', { name: 'Hospital Handover', exact: true }).click()
    await clickForResponse(hospitalSession.page, hospitalSession.page.getByRole('dialog', { name: 'Hospital Handover' }).getByRole('button', { name: 'Confirm Handover' }), 'POST', `/incidents/${id}/handover`, 200)
    handedOver = true
    await expect(receiving.getByText('Handover completed', { exact: true })).toBeVisible()

    // Reloading preserves session and workspace bar; signing out revokes session cleanly.
    await crewSession.page.reload()
    await expect(crewSession.page.getByRole('heading', { name: 'Crew Dashboard', exact: true })).toBeVisible()
    await expect(crewSession.page.getByTestId('workspace-code')).toHaveText(workspaceCode)

    await crewSession.page.getByRole('button', { name: 'Account menu' }).click()
    await clickForResponse(crewSession.page, crewSession.page.getByRole('button', { name: 'Sign out' }), 'POST', '/auth/logout', 200)
    await expect(crewSession.page.getByRole('button', { name: 'Sign In', exact: true })).toBeVisible()
    expect((await crewSession.page.request.get(`${API}/auth/me`)).status()).toBe(401)
  } finally {
    if (cleanupIncidentId && !handedOver) {
      const stateResp = await crewSession.page.request.get(`${API}/incidents/${cleanupIncidentId}`)
      if (stateResp.ok()) {
        const inc = await stateResp.json()
        const csrf = (await crewSession.context.cookies()).find((c) => c.name === 'pranaroute_csrf')
        if (csrf && inc.state !== 'HANDED_OVER' && inc.state !== 'CANCELLED') {
          await crewSession.page.request.post(`${API}/incidents/${cleanupIncidentId}/cancel`, {
            data: { expected_state_version: inc.state_version, reason: 'PUBLIC_DEMO_TEST_CLEANUP' },
            headers: { 'X-CSRF-Token': csrf.value, 'Idempotency-Key': crypto.randomUUID() },
          })
        }
      }
    }
    await Promise.all([
      crewSession.context.close(),
      hospitalSession.context.close(),
      sharedDispatch.context.close(),
      unrelatedVisitor.context.close(),
    ])
  }
})

test('invalid shared workspace code shows error and keeps visitor unauthenticated', async ({ page }) => {
  await page.goto('/login')
  const demoSection = page.getByRole('region', { name: 'Public interactive demo' })
  await demoSection.getByRole('button', { name: 'Join Shared Workspace' }).click()
  await demoSection.getByLabel('Shared workspace code').fill('INVALID-CODE-9999')
  await demoSection.getByRole('button', { name: /^Dispatcher\b/i }).click()

  await clickForResponse(page, demoSection.getByRole('button', { name: 'Join Demo Workspace' }), 'POST', '/auth/demo', 401)
  await expect(demoSection.getByRole('alert')).toBeVisible()
  await expect(page).toHaveURL(/\/login$/)
})
