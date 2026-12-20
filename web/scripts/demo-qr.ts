/**
 * Shows a QR code with the demo server's address, for the mobile app's "Scan QR code".
 * Called by scripts/demo-start.ps1; can also be run by hand:
 *
 *   node scripts/demo-qr.ts http://192.168.1.95 ../demo-out/server-qr.png
 *
 * It prints the QR code in the terminal and saves it as a PNG image (to show on the
 * projector or print). The QR code holds only the address, e.g. "http://192.168.1.95",
 * so a phone's normal camera app opens the website with it too.
 */
import { mkdirSync } from 'node:fs'
import { dirname } from 'node:path'
import QRCode from 'qrcode'

const [address, pngPath] = process.argv.slice(2)
if (!address || !pngPath || !/^https?:\/\/[^/\s]+$/.test(address)) {
  console.error('Usage: node scripts/demo-qr.ts http://<laptop-ip> <file.png>')
  process.exit(2)
}

// "M": about 15% of the code can be damaged or badly lit and it still scans.
const options = { errorCorrectionLevel: 'M' } as const

// Small: two rows of modules per line of text, so it fits in a normal terminal.
console.log(await QRCode.toString(address, { ...options, type: 'terminal', small: true }))

mkdirSync(dirname(pngPath), { recursive: true })
await QRCode.toFile(pngPath, address, { ...options, type: 'png', width: 600, margin: 4 })
console.log(`QR code image saved: ${pngPath}`)
