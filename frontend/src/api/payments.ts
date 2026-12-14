import { api } from './client';

export interface CreditPack {
  credits: number
  price_inr: number
}

// Shown only if the server cannot be reached. The real prices come from the server.
export const DEFAULT_PACKS: CreditPack[] = [
  { credits: 100, price_inr: 100 },
  { credits: 500, price_inr: 500 },
  { credits: 1000, price_inr: 1000 },
]

export const formatInr = (amount: number) => `₹${amount.toLocaleString('en-IN')}`

export const fetchPacks = async (): Promise<CreditPack[]> => {
  const response = await api.get('/payments/packs');
  const packs = response.data?.packs
  return Array.isArray(packs) && packs.length ? packs : DEFAULT_PACKS
}

export const createCheckoutSession = async (credits: number) => {
  const response = await api.post('/payments/create-order', { credits });
  return response.data;
};
