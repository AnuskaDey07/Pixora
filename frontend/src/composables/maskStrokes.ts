/** Brush strokes for Erase or replace, in mask pixels (longest side MASK_SIDE). */
export interface Stroke { size: number; points: [number, number][]; colour?: string }

export const MASK_SIDE = 1024

export function drawStrokes(ctx: CanvasRenderingContext2D, strokes: Stroke[], colour: string) {
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  for (const { size, points, colour: own } of strokes) {
    ctx.strokeStyle = own ?? colour
    ctx.lineWidth = size
    ctx.beginPath()
    ctx.moveTo(...points[0])
    // A single click has one point: draw to itself so it leaves a dot.
    for (const p of points.length > 1 ? points.slice(1) : points) ctx.lineTo(...p)
    ctx.stroke()
  }
}

/** White = change, black = keep. */
export function maskDataUrl(strokes: Stroke[], width: number, height: number): string {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')!
  ctx.fillStyle = '#000'
  ctx.fillRect(0, 0, width, height)
  drawStrokes(ctx, strokes, '#fff')
  return canvas.toDataURL('image/png')
}
