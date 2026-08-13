import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import fs from 'node:fs'

export const name = 'dsh-openflowframes'

export const inject = ['tools']

const REPO_ROOT = path.dirname(fileURLToPath(import.meta.url))
const MAX_CAPTURE = 262144

function findPython() {
  const candidates = [
    process.env.OPENFLOWFRAMES_PYTHON,
    process.platform === 'win32'
      ? path.join(REPO_ROOT, 'venv', 'Scripts', 'python.exe')
      : path.join(REPO_ROOT, 'venv', 'bin', 'python'),
    'python',
    'python3',
  ].filter(Boolean)
  for (const candidate of candidates) {
    if (!candidate.includes(path.sep) || fs.existsSync(candidate)) {
      return candidate
    }
  }
  return 'python'
}

function runPython(exec, args) {
  return new Promise((resolve) => {
    const python = findPython()
    const child = spawn(python, ['cli.py', ...args], {
      cwd: REPO_ROOT,
      env: process.env,
      windowsHide: true,
    })
    let out = ''
    let err = ''
    const onAbort = () => { try { child.kill() } catch { /* already dead */ } }
    exec.signal?.addEventListener('abort', onAbort)
    const cap = (chunk, acc) => {
      acc += chunk.toString()
      return acc.length > MAX_CAPTURE ? acc.slice(-MAX_CAPTURE) : acc
    }
    child.stdout.on('data', (d) => { out = cap(d, out) })
    child.stderr.on('data', (d) => { err = cap(d, err) })
    child.on('close', (code) => {
      exec.signal?.removeEventListener('abort', onAbort)
      resolve(code === 0
        ? (out.trim() || '(no output)')
        : `[openflowframes exit ${code}]\n${(out + '\n' + err).trim() || '(no output)'}`)
    })
    child.on('error', (e) => {
      exec.signal?.removeEventListener('abort', onAbort)
      resolve(`Failed to start Python (${python}): ${e.message}\n` +
        'Install Python 3.10+ (or set OPENFLOWFRAMES_PYTHON) and re-clone so ' +
        'packages/rife-ncnn model files are present.')
    })
  })
}

export function apply(ctx) {
  ctx.tools.register({
    name: 'flowframes_probe',
    description:
      'Probe a video file or directory of image frames and return its metadata ' +
      '(resolution, fps, frame count, audio presence) as JSON. Use before ' +
      'flowframes_interpolate to confirm an input is valid.',
    parameters: {
      type: 'object',
      properties: {
        input: {
          type: 'string',
          description: 'Absolute path to a video file or a directory of PNG/JPG/WebP frames',
        },
        fps: {
          type: 'number',
          description: 'Assumed input framerate for frame-directory inputs (default 24)',
        },
      },
      required: ['input'],
    },
    output: {
      schema: { type: 'string' },
      render: (_args, value) => [{ type: 'text', text: value }],
    },
    async execute(args, exec) {
      const argv = ['--probe', '--input', args.input]
      if (typeof args.fps === 'number') argv.push('--fps', String(args.fps))
      return runPython(exec, argv)
    },
  })

  ctx.tools.register({
    name: 'flowframes_interpolate',
    description:
      'Interpolate a video (or directory of frames) to a higher framerate using ' +
      'RIFE models (4.9-4.26) via rife-ncnn-vulkan. Produces an H.264 MP4 with ' +
      'audio preserved, or a PNG frame sequence. Runs headless on CPU or any GPU ' +
      '(AMD/Intel/NVIDIA, no CUDA required). Long-running: one call per job.',
    parameters: {
      type: 'object',
      properties: {
        input: {
          type: 'string',
          description: 'Absolute path to the input video file or frame directory',
        },
        output: {
          type: 'string',
          description: 'Output path: .mp4 file, or a folder when out_mode is png. Default: next to the input',
        },
        factor: {
          type: 'integer',
          minimum: 2,
          maximum: 16,
          description: 'Interpolation factor (default 2)',
        },
        model: {
          type: 'string',
          description: 'RIFE model name or substring, e.g. "RIFE 4.9", "4.15 lite". Default: repo default model',
        },
        crf: {
          type: 'integer',
          minimum: 0,
          maximum: 51,
          description: 'H.264 quality (default 17, lower is better quality)',
        },
        fps: {
          type: 'number',
          description: 'Input framerate when the input is a frame directory (default 24)',
        },
        out_mode: {
          type: 'string',
          enum: ['mp4', 'png'],
          description: 'mp4 video (default) or png frame sequence',
        },
      },
      required: ['input'],
    },
    output: {
      schema: { type: 'string' },
      render: (_args, value) => [{ type: 'text', text: value }],
    },
    async execute(args, exec) {
      const argv = ['--input', args.input]
      if (args.output) argv.push('--output', args.output)
      if (typeof args.factor === 'number') argv.push('--factor', String(args.factor))
      if (args.model) argv.push('--model', args.model)
      if (typeof args.crf === 'number') argv.push('--crf', String(args.crf))
      if (typeof args.fps === 'number') argv.push('--fps', String(args.fps))
      if (args.out_mode) argv.push('--out-mode', args.out_mode)
      return runPython(exec, argv)
    },
  })
}
