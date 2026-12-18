/** Brush strokes and markup shapes, in mask pixels (longest side MASK_SIDE). */
export type Shape = 'pen' | 'arrow' | 'box' | 'text'
export interface Stroke {
  size: number
  points: [number, number][]
  colour?: string
  shape?: Shape
  text?: string
}

export const MASK_SIDE = 1024

export function drawStrokes(ctx: CanvasRenderingContext2D, strokes: Stroke[], colour: string) {
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  for (const { size, points, colour: own, shape, text } of strokes) {
    ctx.strokeStyle = ctx.fillStyle = own ?? colour
    ctx.lineWidth = size
    const [from, to] = [points[0], points[points.length - 1]]
    if (shape === 'text') {
      ctx.font = `600 ${size * 3}px Inter, system-ui, sans-serif`
      ctx.textBaseline = 'middle'
      ctx.fillText(text ?? '', ...from)
      continue
    }
    ctx.beginPath()
    if (shape === 'box') {
      ctx.rect(from[0], from[1], to[0] - from[0], to[1] - from[1])
    } else if (shape === 'arrow') {
      const angle = Math.atan2(to[1] - from[1], to[0] - from[0])
      const head = size * 3.5
      ctx.moveTo(...from)
      ctx.lineTo(...to)
      for (const side of [-1, 1]) {
        ctx.moveTo(...to)
        ctx.lineTo(to[0] - head * Math.cos(angle + side * 0.5), to[1] - head * Math.sin(angle + side * 0.5))
      }
    } else {
      ctx.moveTo(...from)
      // A single click has one point: draw to itself so it leaves a dot.
      for (const p of points.length > 1 ? points.slice(1) : points) ctx.lineTo(...p)
    }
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
