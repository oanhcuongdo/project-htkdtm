import { useState, useCallback, useRef } from 'react'
import { Upload, FileText, CheckCircle2, XCircle, X } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import { Modal } from '../../components/ui/Modal'
import { Button } from '../../components/ui/Button'
import { Progress } from '../../components/ui/Progress'
import { useToast } from '../../components/ui/useToast'
import { cn } from '../../utils/cn'

export const DEFAULT_ALLOWED_EXTENSIONS = [
  'pdf',
  'doc',
  'docx',
  'txt',
  'pptx',
  'md',
  'mp4',
  'mp3',
  'webm',
  'wav',
]

export const DEFAULT_MAX_FILE_SIZE_MB = 100

export interface FileValidationOptions {
  maxSizeMB?: number
  allowedExtensions?: string[]
}

export interface FileValidationResult {
  valid: boolean
  error?: string
}

export function formatFileSize(bytes: number): string {
  if (typeof bytes !== 'number' || !Number.isFinite(bytes) || bytes <= 0) {
    return '0 B'
  }
  if (bytes < 1024) {
    return `${Math.round(bytes)} B`
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function validateUploadFile(
  file: { name: string; size: number; type?: string },
  options: FileValidationOptions = {}
): FileValidationResult {
  const maxSizeMB =
    typeof options.maxSizeMB === 'number' &&
    Number.isFinite(options.maxSizeMB) &&
    options.maxSizeMB > 0
      ? options.maxSizeMB
      : DEFAULT_MAX_FILE_SIZE_MB

  const rawExts =
    Array.isArray(options.allowedExtensions) && options.allowedExtensions.length > 0
      ? options.allowedExtensions
      : DEFAULT_ALLOWED_EXTENSIONS

  const allowedExts = rawExts.map((ext) => ext.trim().toLowerCase().replace(/^\./, '')).filter(Boolean)

  const fileName = (file?.name ?? '').trim()
  if (!fileName) {
    return { valid: false, error: 'Tên tệp không hợp lệ.' }
  }

  const ext = fileName.includes('.') ? fileName.split('.').pop()?.toLowerCase() ?? '' : ''
  if (!ext || !allowedExts.includes(ext)) {
    return {
      valid: false,
      error: `Định dạng .${ext || '?'} chưa hỗ trợ. Chỉ nhận: ${allowedExts.map((e) => `.${e}`).join(', ')}.`,
    }
  }

  if (typeof file?.size !== 'number' || !Number.isFinite(file.size) || file.size <= 0) {
    return { valid: false, error: 'Tệp rỗng (0 B), không thể tải lên.' }
  }

  const maxBytes = maxSizeMB * 1024 * 1024
  if (file.size > maxBytes) {
    return {
      valid: false,
      error: `Tệp vượt quá giới hạn tối đa ${maxSizeMB} MB (${formatFileSize(file.size)}).`,
    }
  }

  return { valid: true }
}

interface UploadItem {
  id: string
  name: string
  size: string
  progress: number
  status: 'ready' | 'uploading' | 'done' | 'error'
  error?: string
  rawFile?: File
}

function describeUploadError(err: unknown, fileName: string): string {
  const e = err as {
    response?: { status?: number; data?: { detail?: unknown } }
    message?: string
    code?: string
  }
  const detail = e?.response?.data?.detail
  const raw = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.join('; ') : ''
  if (raw) return raw
  if (e?.code === 'ERR_NETWORK' || e?.message === 'Network Error') {
    return 'Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.'
  }
  if (e?.response?.status === 429) {
    return 'Bạn tải lên quá nhanh (tối đa 5 tệp/phút). Chờ một chút rồi thử lại.'
  }
  if (e?.response?.status === 413) {
    return `Tệp quá lớn. Dung lượng tối đa là ${DEFAULT_MAX_FILE_SIZE_MB}MB.`
  }
  return e?.message || `Không tải lên được ${fileName}.`
}

export function UploadModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const uploadDoc = useAppStore((s) => s.documents.uploadDocument)
  const toast = useToast()
  const [files, setFiles] = useState<UploadItem[]>([])
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  const refreshList = useAppStore((s) => s.documents.loadDocuments)

  const doUpload = useCallback(
    async (file: UploadItem, rawFile: File) => {
      try {
        await uploadDoc(rawFile, (pct) =>
          setFiles((prev) =>
            prev.map((f) => (f.id === file.id ? { ...f, progress: pct } : f))
          )
        )
        setFiles((prev) =>
          prev.map((f) => (f.id === file.id ? { ...f, progress: 100, status: 'done' } : f))
        )
        await refreshList()
      } catch (err) {
        const message = describeUploadError(err, file.name)
        setFiles((prev) =>
          prev.map((f) => (f.id === file.id ? { ...f, status: 'error', error: message } : f))
        )
        toast({ type: 'error', title: 'Tải lên thất bại', message: `${file.name}: ${message}` })
      }
    },
    [uploadDoc, refreshList, toast]
  )

  const addFiles = (fileList: FileList | null) => {
    if (!fileList) return
    const rawFiles = Array.from(fileList)
    const nextItems: UploadItem[] = rawFiles.map((f, index) => {
      const validation = validateUploadFile({
        name: f.name,
        size: f.size,
        type: f.type,
      })
      const formattedSize = formatFileSize(f.size)
      if (!validation.valid) {
        return {
          id: `${Date.now()}-${index}-rejected-${f.name}`,
          name: f.name,
          size: formattedSize,
          progress: 0,
          status: 'error',
          error: validation.error || 'Tệp không hợp lệ.',
        }
      }
      return {
        id: `${Date.now()}-${index}-${f.name}`,
        name: f.name,
        size: formattedSize,
        progress: 0,
        status: 'ready',
        rawFile: f,
      }
    })
    setFiles((prev) => [...prev, ...nextItems])
  }

  const removeFileItem = (id: string) => {
    setFiles((prev) => prev.filter((f) => f.id !== id))
  }

  const readyFiles = files.filter((f) => f.status === 'ready' && f.rawFile)
  const isUploading = files.some((f) => f.status === 'uploading')
  const hasValidationErrors = files.some((f) => f.status === 'error')

  const handleStartUpload = () => {
    if (readyFiles.length === 0 || isUploading) return
    setFiles((prev) =>
      prev.map((f) => (f.status === 'ready' && f.rawFile ? { ...f, status: 'uploading' } : f))
    )
    readyFiles.forEach((item) => {
      if (item.rawFile) {
        void doUpload(item, item.rawFile)
      }
    })
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    addFiles(e.dataTransfer.files)
  }

  return (
    <Modal
      open={open}
      onClose={() => {
        setFiles([])
        onClose()
      }}
      title="Tải lên tài liệu"
      description="Kéo thả tệp hoặc bấm để chọn tệp từ thiết bị"
      size="md"
      footer={
        <>
          <Button variant="ghost" onClick={() => { setFiles([]); onClose() }}>
            Hủy
          </Button>
          <Button
            variant="outline"
            onClick={() => inputRef.current?.click()}
            icon={<Upload className="h-4 w-4" />}
          >
            Chọn tệp từ máy
          </Button>
          <Button
            onClick={handleStartUpload}
            disabled={readyFiles.length === 0 || isUploading}
            loading={isUploading}
            icon={<Upload className="h-4 w-4" />}
          >
            Bắt đầu tải lên{readyFiles.length > 0 ? ` (${readyFiles.length})` : ''}
          </Button>
        </>
      }
    >
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={cn(
          'flex cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-10 transition',
          dragging
            ? 'border-primary bg-primary/5 scale-[1.01]'
            : 'border-border bg-muted/30 hover:border-primary/40 hover:bg-muted/50'
        )}
      >
        <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <Upload className="h-6 w-6" />
        </div>
        <div className="text-center">
          <p className="text-sm font-semibold text-foreground">
            {dragging ? 'Thả tệp vào đây' : 'Nhấn để chọn tệp hoặc kéo & thả vào đây'}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            PDF, DOCX, TXT, PPTX, MD, MP4, MP3, WebM, WAV · tối đa {DEFAULT_MAX_FILE_SIZE_MB}MB
          </p>
        </div>
      </div>

      <input
        ref={inputRef}
        type="file"
        multiple
        accept={DEFAULT_ALLOWED_EXTENSIONS.map((ext) => `.${ext}`).join(',')}
        onChange={(e) => {
          addFiles(e.target.files)
          e.target.value = ''
        }}
        className="hidden"
      />

      {hasValidationErrors && readyFiles.length === 0 && (
        <p role="alert" className="mt-3 text-xs text-destructive font-medium">
          Vui lòng chọn tệp hợp lệ để mở khóa nút tải lên.
        </p>
      )}

      {files.length > 0 && (
        <div className="mt-4 grid gap-2 max-h-64 overflow-y-auto scrollbar-thin">
          {files.map((f) => (
            <div
              key={f.id}
              className="flex items-center gap-3 rounded-lg border border-border bg-surface-elevated p-3"
            >
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                {f.status === 'done' ? (
                  <CheckCircle2 className="h-5 w-5 text-success" />
                ) : f.status === 'error' ? (
                  <XCircle className="h-5 w-5 text-destructive" />
                ) : (
                  <FileText className="h-5 w-5 text-muted-foreground" />
                )}
              </div>
              <div className="flex-1 min-w-0">
                <p className="truncate text-sm font-medium text-foreground">{f.name}</p>
                {f.status === 'uploading' ? (
                  <div className="mt-1.5 flex items-center gap-2">
                    <Progress value={f.progress} variant="default" size="sm" />
                    <span className="shrink-0 text-2xs text-muted-foreground tabular-nums w-12 text-right">
                      {f.progress}%
                    </span>
                  </div>
                ) : f.status === 'done' ? (
                  <p className="mt-1 text-2xs text-success">Đã tải lên — đang xử lý AI…</p>
                ) : f.status === 'ready' ? (
                  <p className="mt-1 text-2xs text-primary font-medium">Hợp lệ · Sẵn sàng tải lên</p>
                ) : (
                  <p className="mt-1 text-2xs text-destructive">{f.error || 'Tải lên thất bại.'}</p>
                )}
                <p className="mt-0.5 text-2xs text-muted-foreground">{f.size}</p>
              </div>
              {f.status !== 'uploading' && (
                <button
                  type="button"
                  onClick={() => removeFileItem(f.id)}
                  aria-label={`Xóa ${f.name}`}
                  className="p-1 rounded-md text-muted-foreground hover:text-foreground hover:bg-muted shrink-0"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </Modal>
  )
}
