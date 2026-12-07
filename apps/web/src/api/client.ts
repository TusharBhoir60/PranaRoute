import axios, { AxiosInstance, AxiosError, InternalAxiosRequestConfig } from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'
const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000'

class ApiClient {
  private client: AxiosInstance
  private csrfToken: string | null = null

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      withCredentials: true,
      headers: {
        'Content-Type': 'application/json',
      },
    })

    // Request interceptor for idempotency key and CSRF
    this.client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
      // Add idempotency key for mutations
      if (['post', 'put', 'patch', 'delete'].includes(config.method || '')) {
        config.headers['Idempotency-Key'] = crypto.randomUUID()
      }

      // Add CSRF token for mutations
      if (this.csrfToken && ['post', 'put', 'patch', 'delete'].includes(config.method || '')) {
        config.headers['X-CSRF-Token'] = this.csrfToken
      }

      return config
    })

    // Response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError) => {
        if (error.response?.status === 401) {
          // Clear auth and redirect to login
          window.location.href = '/login'
        }
        return Promise.reject(error)
      }
    )
  }

  setCsrfToken(token: string) {
    this.csrfToken = token
  }

  // Auth
  async login(login: string, password: string) {
    const response = await this.client.post('/auth/login', { login, password })
    return response.data
  }

  async logout() {
    const response = await this.client.post('/auth/logout')
    return response.data
  }

  async getMe() {
    const response = await this.client.get('/auth/me')
    return response.data
  }

  // Incidents
  async createIncident(data: any) {
    const response = await this.client.post('/incidents', data)
    return response.data
  }

  async listIncidents(params?: { state?: string }) {
    const response = await this.client.get('/incidents', { params })
    return response.data
  }

  async getIncident(id: string) {
    const response = await this.client.get(`/incidents/${id}`)
    return response.data
  }

  async confirmIntake(id: string, data: any) {
    const response = await this.client.post(`/incidents/${id}/intake`, data)
    return response.data
  }

  async markEnRoute(id: string, data: any) {
    const response = await this.client.post(`/incidents/${id}/en-route`, data)
    return response.data
  }

  async confirmDestination(id: string, data: any) {
    const response = await this.client.post(`/incidents/${id}/destination`, data)
    return response.data
  }

  async submitVitals(id: string, data: any) {
    const response = await this.client.post(`/incidents/${id}/vitals`, data)
    return response.data
  }

  async markArrived(id: string, data: any) {
    const response = await this.client.post(`/incidents/${id}/arrive`, data)
    return response.data
  }

  async handover(id: string, data: any) {
    const response = await this.client.post(`/incidents/${id}/handover`, data)
    return response.data
  }

  async cancelIncident(id: string, data: any) {
    const response = await this.client.post(`/incidents/${id}/cancel`, data)
    return response.data
  }

  // Ranking
  async rankHospitals(id: string, data: any) {
    const response = await this.client.post(`/incidents/${id}/rank`, data)
    return response.data
  }

  // Requests
  async createRequest(incidentId: string, data: any) {
    const response = await this.client.post(`/incidents/${incidentId}/requests`, data)
    return response.data
  }

  async acceptRequest(requestId: string, data: any) {
    const response = await this.client.post(`/requests/${requestId}/accept`, data)
    return response.data
  }

  async rejectRequest(requestId: string, data: any) {
    const response = await this.client.post(`/requests/${requestId}/reject`, data)
    return response.data
  }

  // Holds
  async renewHold(holdId: string, data: any) {
    const response = await this.client.post(`/holds/${holdId}/renew`, data)
    return response.data
  }

  async releaseHold(holdId: string, data: any) {
    const response = await this.client.post(`/holds/${holdId}/release`, data)
    return response.data
  }

  // Hospitals
  async listHospitals() {
    const response = await this.client.get('/hospitals')
    return response.data
  }

  async getHospital(id: string) {
    const response = await this.client.get(`/hospitals/${id}`)
    return response.data
  }

  async submitReadiness(facilityId: string, data: any) {
    const response = await this.client.post(`/hospitals/${facilityId}/readiness`, data)
    return response.data
  }

  async listHospitalRequests(facilityId: string, state?: string) {
    const response = await this.client.get(`/hospitals/${facilityId}/requests`, {
      params: { state },
    })
    return response.data
  }

  // Events
  async getEvents(incidentId: string, after: number = 0, limit: number = 100) {
    const response = await this.client.get(`/incidents/${incidentId}/events`, {
      params: { after, limit },
    })
    return response.data
  }

  // Simulation
  async resetSimulation(scenario: string = 'default') {
    const response = await this.client.post('/simulation/reset', { fixture_scenario: scenario, confirm: true })
    return response.data
  }
}

export const api = new ApiClient()

// WebSocket connection manager
export class WebSocketManager {
  private ws: WebSocket | null = null
  private incidentId: string | null = null
  private handlers: Map<string, (data: any) => void> = new Map()
  private reconnectAttempts = 0
  private maxReconnectAttempts = 5
  private reconnectDelay = 1000

  connect(incidentId: string, onMessage: (data: any) => void) {
    this.incidentId = incidentId
    this.handlers.set('message', onMessage)

    const wsUrl = `${WS_BASE_URL}/ws/incidents/${incidentId}`
    this.ws = new WebSocket(wsUrl)

    this.ws.onopen = () => {
      console.log('WebSocket connected')
      this.reconnectAttempts = 0
    }

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        this.handlers.get('message')?.(data)
      } catch (e) {
        console.error('Failed to parse WebSocket message', e)
      }
    }

    this.ws.onclose = () => {
      console.log('WebSocket disconnected')
      this.attemptReconnect(onMessage)
    }

    this.ws.onerror = (error) => {
      console.error('WebSocket error', error)
    }
  }

  private attemptReconnect(onMessage: (data: any) => void) {
    if (this.reconnectAttempts < this.maxReconnectAttempts && this.incidentId) {
      this.reconnectAttempts++
      setTimeout(() => {
        console.log(`Reconnecting... (attempt ${this.reconnectAttempts})`)
        this.connect(this.incidentId!, onMessage)
      }, this.reconnectDelay * this.reconnectAttempts)
    }
  }

  disconnect() {
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
    this.incidentId = null
    this.handlers.clear()
    this.reconnectAttempts = 0
  }

  send(data: any) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    }
  }
}

export const wsManager = new WebSocketManager()