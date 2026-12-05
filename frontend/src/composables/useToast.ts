import { reactive } from 'vue'

export type ToastKind = 'success' | 'error' | 'info'
export interface Toast {
  id: number
  kind: ToastKind
  message: string
  actionLabel?: string
  onAction?: () => void
  duration: number
}
export interface ConfirmRequest {
  title: string
  message: string
  confirmLabel: string
  cancelLabel: string
  danger: boolean
  resolve: (ok: boolean) => void
}

const state = reactive<{ toasts: Toast[]; confirm: ConfirmRequest | null }>({ toasts: [], confirm: null })
const timers = new Map<number, ReturnType<typeof setTimeout>>()
let nextId = 1

export function dismissToast(id: number) {
  const t = timers.get(id)
  if (t) clearTimeout(t)
  timers.delete(id)
  state.toasts = state.toasts.filter((x) => x.id !== id)
}

export function holdToast(id: number) {
  const t = timers.get(id)
  if (t) clearTimeout(t)
  timers.delete(id)
}

export function releaseToast(id: number, ms = 2000) {
  holdToast(id)
  timers.set(id, setTimeout(() => dismissToast(id), ms))
}

export function notify(
  message: string,
  opts: { kind?: ToastKind; actionLabel?: string; onAction?: () => void; duration?: number } = {},
) {
  const id = nextId++
  const duration = opts.duration ?? (opts.actionLabel ? 6000 : 4000)
  state.toasts = [...state.toasts.slice(-3), { id, kind: opts.kind ?? 'success', message, actionLabel: opts.actionLabel, onAction: opts.onAction, duration }]
  timers.set(id, setTimeout(() => dismissToast(id), duration))
  return id
}

export function askConfirm(opts: { title: string; message: string; confirmLabel?: string; cancelLabel?: string; danger?: boolean }): Promise<boolean> {
  return new Promise((resolve) => {
    state.confirm?.resolve(false)
    state.confirm = {
      title: opts.title,
      message: opts.message,
      confirmLabel: opts.confirmLabel ?? 'Confirm',
      cancelLabel: opts.cancelLabel ?? 'Cancel',
      danger: opts.danger ?? false,
      resolve,
    }
  })
}

export function answerConfirm(ok: boolean) {
  const c = state.confirm
  state.confirm = null
  c?.resolve(ok)
}

export function useToastState() {
  return state
}
