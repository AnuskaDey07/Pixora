import { api } from './client';

export const createCheckoutSession = async (credits: number) => {
  const response = await api.post('/payments/create-order', { credits });
  return response.data;
};