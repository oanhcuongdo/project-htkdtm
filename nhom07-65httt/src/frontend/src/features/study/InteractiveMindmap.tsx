import { useEffect, useMemo, useRef, useState } from 'react'
import {
  Check,
  Copy,
  Download,
  Maximize2,
  Minus,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  X,
} from 'lucide-react'
import { Transformer } from 'markmap-lib'
import { Markmap } from 'markmap-view'
import { useToast } from '../../components/ui/useToast'
import { cn } from '../../utils/cn'

interface InteractiveMindmapProps {
  markdown: string
  title?: string
  className?: string
  onRegenerate?: () => void
  isRegenerating?: boolean
}

export interface MindmapOutlineNode {
  id: string
  label: string
  depth: number
  children: MindmapOutlineNode[]
}

function cleanNodeLabel(raw: string): string {
  return raw
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/__(.*?)__/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .trim()
}

export function parseMindmapNodes(markdown: string): MindmapOutlineNode[] {
  if (typeof markdown !== 'string' || !markdown.trim()) return []

  const roots: MindmapOutlineNode[] = []
  const stack: MindmapOutlineNode[] = []
  const lines = markdown.split(/\r?\n/)
  let lastHeadingDepth = 0
  let counter = 0

  for (const rawLine of lines) {
    if (!rawLine.trim()) continue

    const headingMatch = rawLine.match(/^\s*(#{1,6})\s+(.+)$/)
    const bulletMatch = rawLine.match(/^(\s*)[-*+]\s+(.+)$/)

    let depth: number
    let rawLabel: string

    if (headingMatch) {
      depth = headingMatch[1].length - 1
      rawLabel = headingMatch[2]
      lastHeadingDepth = depth
    } else if (bulletMatch) {
      const indentSpaces = bulletMatch[1].replace(/\t/g, '  ').length
      const indentLevel = Math.floor(indentSpaces / 2)
      depth = lastHeadingDepth + 1 + indentLevel
      rawLabel = bulletMatch[2]
    } else {
      continue
    }

    const label = cleanNodeLabel(rawLabel)
    if (!label) continue

    counter += 1
    const node: MindmapOutlineNode = {
      id: `node-${counter}`,
      label,
      depth,
      children: [],
    }

    while (stack.length > 0 && stack[stack.length - 1].depth >= depth) {
      stack.pop()
    }

    if (stack.length === 0) {
      roots.push(node)
    } else {
      stack[stack.length - 1].children.push(node)
    }

    stack.push(node)
  }

  return roots
}

export function searchMindmapNodes(
  input: string | MindmapOutlineNode[],
  query: string
): MindmapOutlineNode[] {
  const normalizedQuery = (query ?? '').trim().toLowerCase()
  if (!normalizedQuery) return []

  const roots = typeof input === 'string' ? parseMindmapNodes(input) : input
  if (!Array.isArray(roots) || roots.length === 0) return []

  const matches: MindmapOutlineNode[] = []

  const traverse = (nodes: MindmapOutlineNode[]) => {
    for (const node of nodes) {
      if ((node?.label ?? '').toLowerCase().includes(normalizedQuery)) {
        matches.push(node)
      }
      if (Array.isArray(node?.children) && node.children.length > 0) {
        traverse(node.children)
      }
    }
  }

  traverse(roots)
  return matches
}

export function exportMindmapToMarkdown(
  input: string | MindmapOutlineNode[],
  rootTitle?: string
): string {
  const roots = typeof input === 'string' ? parseMindmapNodes(input) : input
  const safeTitle = rootTitle?.trim() || ''

  if (!Array.isArray(roots) || roots.length === 0) {
    return safeTitle ? `# ${safeTitle}\n\n_Chưa có nội dung sơ đồ tư duy._` : ''
  }

  const lines: string[] = []

  const renderNode = (node: MindmapOutlineNode, level: number) => {
    const label = (node.label ?? '').trim()
    if (!label) return
    if (level === 0) {
      lines.push(`# ${label}`)
    } else if (level === 1) {
      lines.push(`## ${label}`)
    } else {
      const indent = '  '.repeat(level - 2)
      lines.push(`${indent}- ${label}`)
    }

    if (Array.isArray(node.children)) {
      for (const child of node.children) {
        renderNode(child, level + 1)
      }
    }
  }

  for (const root of roots) {
    renderNode(root, 0)
  }

  return lines.join('\n')
}

const transformer = new Transformer()

export function InteractiveMindmap({
  markdown,
  title = 'Sơ đồ tư duy',
  className,
  onRegenerate,
  isRegenerating = false,
}: InteractiveMindmapProps) {
  const toast = useToast()
  const containerRef = useRef<HTMLDivElement | null>(null)
  const svgRef = useRef<SVGSVGElement | null>(null)
  const markmapInstanceRef = useRef<Markmap | null>(null)
  const [copied, setCopied] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')

  const outlineNodes = useMemo(() => parseMindmapNodes(markdown), [markdown])
  const matchedNodes = useMemo(
    () => searchMindmapNodes(outlineNodes, searchQuery),
    [outlineNodes, searchQuery]
  )

  useEffect(() => {
    const svg = svgRef.current
    if (!svg || !markdown) return

    const syncSvgPixels = () => {
      const rect = containerRef.current?.getBoundingClientRect()
      const width = Math.max(320, Math.round(rect?.width || 800))
      const height = Math.max(400, Math.round(rect?.height || 440))
      svg.setAttribute('width', String(width))
      svg.setAttribute('height', String(height))
    }

    try {
      syncSvgPixels()
      const { root } = transformer.transform(markdown)

      if (!markmapInstanceRef.current) {
        // Create new markmap instance with nice pedagogical styling
        markmapInstanceRef.current = Markmap.create(
          svg,
          {
            autoFit: true,
            duration: 300,
            spacingHorizontal: 80,
            spacingVertical: 12,
            paddingX: 16,
          },
          root
        )
      } else {
        // Update existing instance
        markmapInstanceRef.current.setData(root)
        markmapInstanceRef.current.fit()
      }
    } catch (err) {
      console.error('Failed to render markmap:', err)
    }

    const handleResize = () => {
      syncSvgPixels()
      try {
        markmapInstanceRef.current?.fit()
      } catch {
        // Ignore fit errors during resize
      }
    }
    window.addEventListener('resize', handleResize)
    return () => window.removeEventListener('resize', handleResize)
  }, [markdown])

  const handleZoomIn = () => {
    markmapInstanceRef.current?.rescale(1.25)
  }

  const handleZoomOut = () => {
    markmapInstanceRef.current?.rescale(0.8)
  }

  const handleFit = () => {
    markmapInstanceRef.current?.fit()
  }

  const handleExportSvg = () => {
    if (!svgRef.current) return
    try {
      const svgData = new XMLSerializer().serializeToString(svgRef.current)
      const blob = new Blob([svgData], { type: 'image/svg+xml;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `${title.replace(/[^a-zA-Z0-9_À-ɏḀ-ỿ]+/g, '_')}_mindmap.svg`
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(url)
      toast({ type: 'success', title: 'Đã tải xuống sơ đồ tư duy (SVG)' })
    } catch (err) {
      console.error('Failed to export mindmap SVG:', err)
      toast({ type: 'error', title: 'Không thể xuất file SVG' })
    }
  }

  const handleCopyMarkdown = async () => {
    const formatted = exportMindmapToMarkdown(outlineNodes, title) || markdown
    try {
      if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(formatted)
      }
      setCopied(true)
      toast({ type: 'success', title: 'Đã sao chép cấu trúc Markdown' })
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      toast({ type: 'error', title: 'Không thể sao chép Markdown' })
    }
  }

  return (
    <div
      className={cn(
        'relative flex flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-xs',
        className
      )}
    >
      {/* Mindmap Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 bg-muted/40 px-3 py-2 text-xs">
        <div className="flex items-center gap-2">
          <span className="flex items-center gap-1 font-bold text-foreground">
            <Sparkles className="h-3.5 w-3.5 text-primary" />
            {title}
          </span>
          <span className="hidden sm:inline-block text-2xs text-muted-foreground">
            · Nhấp chuột vào nút để mở/thu gọn nhánh
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={handleZoomIn}
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-border/80 bg-background hover:bg-muted text-foreground transition-colors cursor-pointer"
            title="Phóng to"
          >
            <Plus className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleZoomOut}
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-border/80 bg-background hover:bg-muted text-foreground transition-colors cursor-pointer"
            title="Thu nhỏ"
          >
            <Minus className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleFit}
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-border/80 bg-background hover:bg-muted text-foreground transition-colors cursor-pointer"
            title="Vừa vặn màn hình"
          >
            <Maximize2 className="h-3.5 w-3.5" />
          </button>

          <div className="h-4 w-px bg-border/80 mx-0.5" />

          <button
            type="button"
            onClick={() => void handleCopyMarkdown()}
            className="flex h-7 items-center gap-1 px-2 rounded-lg border border-border/80 bg-background hover:bg-muted text-foreground transition-colors text-2xs font-medium cursor-pointer"
            title="Sao chép Markdown"
          >
            {copied ? <Check className="h-3 w-3 text-emerald-500" /> : <Copy className="h-3 w-3" />}
            <span className="hidden md:inline">{copied ? 'Đã sao chép' : 'Sao chép Markdown'}</span>
          </button>

          <button
            type="button"
            onClick={handleExportSvg}
            className="flex h-7 items-center gap-1 px-2 rounded-lg border border-border/80 bg-background hover:bg-muted text-foreground transition-colors text-2xs font-medium cursor-pointer"
            title="Tải ảnh SVG"
          >
            <Download className="h-3 w-3 text-primary" />
            <span className="hidden md:inline">Tải SVG</span>
          </button>

          {onRegenerate && (
            <button
              type="button"
              disabled={isRegenerating}
              onClick={onRegenerate}
              className="flex h-7 items-center gap-1 px-2 rounded-lg border border-primary/30 bg-primary/10 hover:bg-primary/20 text-primary transition-colors text-2xs font-semibold cursor-pointer disabled:opacity-50"
              title="Làm mới sơ đồ bằng AI"
            >
              <RefreshCw className={cn('h-3 w-3', isRegenerating && 'animate-spin')} />
              <span className="hidden sm:inline">Làm mới AI</span>
            </button>
          )}
        </div>
      </div>

      {/* Node Quick Search Bar */}
      <div className="border-b border-border/60 bg-background/80 px-3 py-2 space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[180px]">
            <Search className="h-3.5 w-3.5 text-muted-foreground absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm nhanh node trong sơ đồ tư duy..."
              aria-label="Tìm kiếm node mindmap"
              className="w-full h-7 pl-8 pr-7 rounded-lg border border-border bg-background text-xs text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/30"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                aria-label="Xóa từ khóa tìm node"
                className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
          {searchQuery.trim() && (
            <span className="text-2xs font-semibold text-primary tabular-nums">
              {matchedNodes.length} node khớp
            </span>
          )}
        </div>

        {searchQuery.trim() && (
          <div className="flex flex-wrap items-center gap-1.5">
            {matchedNodes.length === 0 ? (
              <span className="text-2xs text-muted-foreground">
                Không tìm thấy node phù hợp với &ldquo;{searchQuery.trim()}&rdquo;.
              </span>
            ) : (
              matchedNodes.slice(0, 8).map((node) => (
                <span
                  key={node.id}
                  className="inline-flex items-center rounded-md border border-primary/25 bg-primary/10 px-2 py-0.5 text-2xs font-medium text-primary"
                >
                  {node.label}
                </span>
              ))
            )}
          </div>
        )}
      </div>

      {/* SVG Canvas */}
      <div ref={containerRef} className="relative flex-1 min-h-[400px] w-full bg-background/50">
        <svg
          ref={svgRef}
          width={800}
          height={440}
          className="block h-full w-full min-h-[400px] touch-none cursor-grab active:cursor-grabbing select-none"
        />
      </div>
    </div>
  )
}
