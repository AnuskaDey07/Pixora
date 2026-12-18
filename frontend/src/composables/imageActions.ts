/** Download, share and copy for a picture at any URL. */
import { notify } from './useToast'

export type Format = 'png' | 'jpeg' | 'webp'

export async function toBlob(url: string, format?: Format): Promise<Blob> {
  const response = await fetch(url)
  if (!response.ok) throw new Error('image_unavailable')
  const blob = await response.blob()
  if (!format || blob.type === `image/${format}`) return blob
  const bitmap = await createImageBitmap(blob)
  const canvas = document.createElement('canvas')
  canvas.width = bitmap.width
  canvas.height = bitmap.height
  const ctx = canvas.getContext('2d')!
  if (format === 'jpeg') { ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, canvas.width, canvas.height) }
  ctx.drawImage(bitmap, 0, 0)
  return new Promise((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('no blob'))), `image/${format}`, 0.95))
}

/** Reads the real picture type from the first bytes, since servers often label files generically. */
async function sniff(blob: Blob): Promise<string> {
  const head = new Uint8Array(await blob.slice(0, 12).arrayBuffer())
  const ascii = (from: number, to: number) => String.fromCharCode(...head.slice(from, to))
  if (head[0] === 0x89 && ascii(1, 4) === 'PNG') return 'image/png'
  if (head[0] === 0xff && head[1] === 0xd8) return 'image/jpeg'
  if (ascii(0, 4) === 'RIFF' && ascii(8, 12) === 'WEBP') return 'image/webp'
  return blob.type || 'image/png'
}

const extension = (b: Blob) => (b.type === 'image/jpeg' ? 'jpg' : b.type.split('/')[1] || 'png')

export async function downloadImage(url: string, name: string, format?: Format) {
  try {
    const blob = await toBlob(url, format)
    const local = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = local
    link.download = `${name}.${extension(blob)}`
    link.click()
    setTimeout(() => URL.revokeObjectURL(local), 1000)
  } catch {
    notify("Couldn't download the image", { kind: 'error' })
  }
}

export async function copyImage(url: string) {
  try {
    // Passing the promise keeps the click "active" in browsers that require it.
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': toBlob(url, 'png') })])
    notify('Image copied')
  } catch {
    notify("This browser didn't allow copying the image", { kind: 'error' })
  }
}

export async function shareImage(url: string) {
  try {
    const raw = await toBlob(url)
    // A file with the right type and name keeps its see-through background.
    // Many apps only accept PNG, so WebP is converted without losing transparency.
    let type = await sniff(raw)
    let blob = raw.slice(0, raw.size, type)
    if (type === 'image/webp') { blob = await toBlob(url, 'png'); type = 'image/png' }
    const file = new File([blob], `pixora.${extension(blob)}`, { type })
    if (navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file] })
    else await copyImage(url)
  } catch (e: any) {
    if (e?.name !== 'AbortError') notify("Couldn't share the image", { kind: 'error' })
  }
}
