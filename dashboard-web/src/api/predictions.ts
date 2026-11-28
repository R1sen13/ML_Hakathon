import { apiRequest } from './client'
import type { PredictionRequest, PredictionResponse } from '../types/prediction'

export function predict(data: PredictionRequest) {
  return apiRequest<PredictionResponse>('/predict', {
    method: 'POST',
    body: JSON.stringify(data),
  })
}
