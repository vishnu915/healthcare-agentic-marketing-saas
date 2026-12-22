import { useMemo, useRef, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, BookOpenCheck, Check, CircleAlert, Clock3, FileText, RefreshCw, RotateCcw, Search, ShieldCheck, Sparkles, Trash2, Upload } from 'lucide-react'
import { toast } from '../services/toast'
import { api, uploadKnowledgeDocument } from '../services/api'
import type { KnowledgeDocumentRecord, KnowledgeSearchResult } from '../types'
import { useAuth } from '../stores/auth'
import { Badge, Button, Card, PageHeading, Textarea } from '../components/ui'
import './knowledge.css'

type SourceFilter = 'all' | 'indexed' | 'processing' | 'failed'
const allowedExtensions = ['PDF', 'DOCX', 'TXT', 'MD', 'CSV']
const suggestions = [
  'How does the clinic describe booking?',
  'Which services are currently offered?',
  'What should patients know before a visit?',
]

function sourceDate(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.valueOf())) return 'Date unavailable'
  return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }).format(date)
}

function sourceStatus(status: string): { label: string; tone: 'green' | 'amber' | 'neutral' } {
  if (status === 'indexed') return { label: 'Indexed', tone: 'green' }
  if (status === 'processing') return { label: 'Processing', tone: 'amber' }
  if (status === 'failed') return { label: 'Needs attention', tone: 'neutral' }
  return { label: status.replaceAll('_', ' '), tone: 'amber' }
}

export function KnowledgeWorkspacePage() {
  const role = useAuth((state) => state.role)
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const canManage = role === 'owner' || role === 'marketing_manager'
  const [query, setQuery] = useState('')
  const [sourceTerm, setSourceTerm] = useState('')
  const [filter, setFilter] = useState<SourceFilter>('all')
  const [isDragging, setIsDragging] = useState(false)
  const [fileError, setFileError] = useState('')

  const documentsQuery = useQuery<KnowledgeDocumentRecord[]>({
    queryKey: ['knowledge-documents'],
    queryFn: api.knowledgeDocuments,
  })
  const documents: KnowledgeDocumentRecord[] = documentsQuery.data ?? []
  const upload = useMutation({
    mutationFn: uploadKnowledgeDocument,
    onSuccess: () => {
      setFileError('')
      toast('Knowledge document indexed')
      void queryClient.invalidateQueries({ queryKey: ['knowledge-documents'] })
    },
  })
  const remove = useMutation({
    mutationFn: api.deleteKnowledgeDocument,
    onSuccess: () => {
      toast('Document removed from clinic knowledge')
      void queryClient.invalidateQueries({ queryKey: ['knowledge-documents'] })
    },
  })
  const reindex = useMutation({
    mutationFn: api.reindexKnowledgeDocument,
    onSuccess: () => {
      toast('Document re-indexed')
      void queryClient.invalidateQueries({ queryKey: ['knowledge-documents'] })
    },
  })
  const search = useMutation({ mutationFn: (searchQuery: string) => api.searchKnowledge(searchQuery) })

  const counts = useMemo(() => ({
    all: documents.length,
    indexed: documents.filter((document) => document.ingestion_status === 'indexed').length,
    processing: documents.filter((document) => document.ingestion_status === 'processing').length,
    failed: documents.filter((document) => document.ingestion_status === 'failed').length,
    chunks: documents.reduce((sum, document) => sum + (document.chunk_count || 0), 0),
  }), [documents])

  const visibleDocuments = useMemo(() => documents
    .filter((document) => filter === 'all' || document.ingestion_status === filter)
    .filter((document) => document.source_name.toLowerCase().includes(sourceTerm.trim().toLowerCase()))
    .sort((a, b) => new Date(b.created_at).valueOf() - new Date(a.created_at).valueOf()), [documents, filter, sourceTerm])

  const acceptFile = (file?: File) => {
    if (!file) return
    setFileError('')
    if (file.size > 8 * 1024 * 1024) {
      setFileError('This file is larger than 8 MB. Choose a smaller source document.')
      return
    }
    upload.mutate(file)
  }

  const runSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const cleanQuery = query.trim()
    if (cleanQuery.length >= 3) search.mutate(cleanQuery)
  }

  const filters: { key: SourceFilter; label: string; count: number }[] = [
    { key: 'all', label: 'All sources', count: counts.all },
    { key: 'indexed', label: 'Indexed', count: counts.indexed },
    { key: 'processing', label: 'Processing', count: counts.processing },
    { key: 'failed', label: 'Needs attention', count: counts.failed },
  ]

  return <div className="page-content knowledge-page">
    <PageHeading
      eyebrow="CLINIC KNOWLEDGE · SOURCE LIBRARY"
      title="Knowledge base"
      description="Keep approved clinic guidance in one place. Your AI team retrieves and cites these sources when building a strategy."
      action={<div className="kb-heading-actions"><Badge tone="blue"><ShieldCheck size={12}/> Tenant isolated</Badge>{canManage && <Button onClick={() => inputRef.current?.click()}><Upload size={14}/> Add a source</Button>}</div>}
    />

    <div className="kb-privacy-banner">
      <span className="kb-privacy-icon"><ShieldCheck size={17}/></span>
      <div><strong>Keep patient information out of this library</strong><p>Upload clinic-approved marketing guidance, service descriptions, fees and FAQs. Do not add patient records or special-category information.</p></div>
      <Badge tone="neutral">Clinic-approved sources only</Badge>
    </div>

    <section className="kb-summary" aria-label="Knowledge library summary">
      <Card className="kb-summary-card"><span className="kb-summary-icon"><BookOpenCheck size={16}/></span><div><span>Library sources</span><strong>{counts.all}</strong></div><small>Documents in this workspace</small></Card>
      <Card className="kb-summary-card"><span className="kb-summary-icon kb-summary-icon-green"><Check size={16}/></span><div><span>Ready for retrieval</span><strong>{counts.indexed}</strong></div><small>Indexed and searchable</small></Card>
      <Card className="kb-summary-card"><span className="kb-summary-icon kb-summary-icon-blue"><Sparkles size={16}/></span><div><span>Source passages</span><strong>{counts.chunks}</strong></div><small>Grounding snippets available</small></Card>
    </section>

    <div className="kb-workspace-grid">
      <main className="kb-library-column">
        <Card className="kb-upload-card">
          <div className="kb-section-heading">
            <div><div className="eyebrow">BUILD YOUR SOURCE LIBRARY</div><h2>Add approved clinic material</h2><p>Files are extracted, split into searchable passages and scoped to this clinic.</p></div>
            <span className="kb-section-heading-icon"><Upload size={18}/></span>
          </div>
          <div
            className={`kb-dropzone${isDragging ? ' is-dragging' : ''}${upload.isPending ? ' is-uploading' : ''}`}
            onDragEnter={(event) => { event.preventDefault(); setIsDragging(true) }}
            onDragOver={(event) => event.preventDefault()}
            onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setIsDragging(false) }}
            onDrop={(event) => { event.preventDefault(); setIsDragging(false); acceptFile(event.dataTransfer.files?.[0]) }}
          >
            <span className="kb-drop-icon">{upload.isPending ? <RefreshCw size={21} className="spin"/> : <Upload size={21}/>}</span>
            <div className="kb-drop-copy"><strong>{isDragging ? 'Drop your source here' : upload.isPending ? 'Indexing your source…' : 'Drag a file here, or choose one'}</strong><span>{upload.isPending ? 'The source will appear in your library when indexing finishes.' : 'PDF, DOCX, TXT, Markdown or CSV · Maximum file size 8 MB'}</span></div>
            <Button variant="secondary" disabled={upload.isPending} onClick={() => inputRef.current?.click()}>{upload.isPending ? 'Please wait' : 'Browse files'} <ArrowRight size={14}/></Button>
            <input ref={inputRef} className="kb-file-input" type="file" accept=".pdf,.docx,.txt,.md,.csv" aria-label="Choose a knowledge source file" disabled={upload.isPending} onChange={(event) => { acceptFile(event.currentTarget.files?.[0]); event.currentTarget.value = '' }}/>
          </div>
          <div className="kb-upload-footer"><div className="kb-file-types">{allowedExtensions.map((extension) => <span key={extension}>{extension}</span>)}</div><span><ShieldCheck size={13}/> Private to this clinic</span></div>
          {(fileError || upload.error) && <div className="kb-inline-error"><CircleAlert size={14}/>{fileError || (upload.error as Error).message}</div>}
        </Card>

        <Card className="kb-sources-card">
          <div className="kb-sources-header"><div><div className="eyebrow">YOUR APPROVED MATERIAL</div><h2>Source library <span>{counts.all}</span></h2><p>Newest sources appear first. Re-index after replacing a file.</p></div><button className="kb-refresh-button" aria-label="Refresh sources" title="Refresh sources" onClick={() => void queryClient.invalidateQueries({ queryKey: ['knowledge-documents'] })}><RefreshCw size={15}/></button></div>
          <div className="kb-library-tools">
            <div className="kb-source-filter"><Search size={15}/><input value={sourceTerm} onChange={(event) => setSourceTerm(event.target.value)} placeholder="Filter source names" aria-label="Filter source names"/></div>
            <div className="kb-filter-tabs" role="group" aria-label="Filter sources by indexing status">{filters.map((item) => <button type="button" key={item.key} className={filter === item.key ? 'active' : ''} aria-pressed={filter === item.key} onClick={() => setFilter(item.key)}>{item.label}<span>{item.count}</span></button>)}</div>
          </div>
          {documentsQuery.isLoading ? <div className="kb-state-box"><RefreshCw size={17} className="spin"/><span>Loading your clinic sources…</span></div>
            : documentsQuery.isError ? <div className="kb-state-box kb-state-error"><CircleAlert size={18}/><strong>Sources could not be loaded</strong><span>{(documentsQuery.error as Error).message}</span><Button variant="secondary" onClick={() => void documentsQuery.refetch()}>Try again</Button></div>
            : visibleDocuments.length ? <div className="kb-document-list">{visibleDocuments.map((document: KnowledgeDocumentRecord) => {
              const status = sourceStatus(document.ingestion_status)
              return <article className="kb-document-row" key={document.id}>
                <span className={`kb-document-type kb-type-${document.file_type.toLowerCase()}`}><FileText size={17}/><small>{document.file_type.toUpperCase()}</small></span>
                <div className="kb-document-info"><strong title={document.source_name}>{document.source_name}</strong><div className="kb-document-meta"><span>{document.chunk_count} passages</span><i/> <span>Added {sourceDate(document.created_at)}</span></div>{document.error && <small className="kb-document-error">{document.error}</small>}</div>
                <Badge tone={status.tone}>{status.label}</Badge>
                {canManage && <div className="kb-document-actions"><button type="button" title="Re-index source" aria-label={`Re-index ${document.source_name}`} disabled={reindex.isPending || document.ingestion_status === 'processing'} onClick={() => reindex.mutate(document.id)}><RotateCcw size={14}/></button><button type="button" title="Remove source" aria-label={`Remove ${document.source_name}`} disabled={remove.isPending} onClick={() => { if (window.confirm(`Remove ${document.source_name} from this clinic's knowledge base?`)) remove.mutate(document.id) }}><Trash2 size={14}/></button></div>}
              </article>
            })}</div> : <div className="kb-empty-library"><span><FileText size={20}/></span><strong>{counts.all ? 'No sources match these filters' : 'Your source library is ready'}</strong><p>{counts.all ? 'Try another status or search term.' : 'Add approved service details, brand guidance or FAQs to ground your next strategy.'}</p>{!counts.all && canManage && <Button variant="secondary" onClick={() => inputRef.current?.click()}><Upload size={14}/> Add your first source</Button>}</div>}
        </Card>
      </main>

      <aside className="kb-tools-column">
        <Card className="kb-search-card">
          <div className="kb-search-title"><span><Search size={17}/></span><div><div className="eyebrow">ASK YOUR SOURCES</div><h2>Semantic search</h2><p>Find approved passages before you build a strategy.</p></div></div>
          <form className="kb-search-form" onSubmit={runSearch}>
            <label htmlFor="kb-search-query">Question or phrase</label>
            <Textarea id="kb-search-query" rows={3} value={query} onChange={(event) => setQuery(event.target.value)} placeholder="e.g. How should we explain appointment booking?"/>
            <Button type="submit" busy={search.isPending} disabled={query.trim().length < 3 || search.isPending}><Search size={14}/> Search the library</Button>
          </form>
          {search.error && <div className="kb-inline-error"><CircleAlert size={14}/>{(search.error as Error).message}</div>}
          {search.data ? <div className="kb-search-results"><div className="kb-results-heading"><strong>{search.data.items.length} source {search.data.items.length === 1 ? 'passage' : 'passages'}</strong><button type="button" onClick={() => search.reset()}>Clear results</button></div>{search.data.items.length ? search.data.items.map((item: KnowledgeSearchResult) => <article className="kb-result-card" key={item.chunk_id}><div className="kb-result-top"><strong>{item.source_name}</strong><Badge tone="blue">{Math.round(item.score * 100)}% match</Badge></div><p>{item.text}</p><small><BookOpenCheck size={12}/>{item.reference}{item.page_number ? ` · Page ${item.page_number}` : ''}</small></article>) : <div className="kb-no-results"><Search size={16}/><span>No matching passages. Try a shorter phrase or add an approved source.</span></div>}</div>
            : <div className="kb-suggestions"><span>Try asking</span>{suggestions.map((suggestion) => <button type="button" key={suggestion} onClick={() => { setQuery(suggestion); search.reset() }}>{suggestion}<ArrowRight size={13}/></button>)}</div>}
          <div className="kb-search-trust"><ShieldCheck size={14}/><span>Every search is filtered to your clinic.</span></div>
        </Card>

        <Card className="kb-pipeline-card">
          <div className="kb-pipeline-title"><span><Sparkles size={15}/></span><div><div className="eyebrow">HOW SOURCES ARE USED</div><h3>From document to grounded output</h3></div></div>
          <div className="kb-pipeline-steps"><div><i>01</i><span><strong>Extract and split</strong><small>Readable source passages are prepared.</small></span></div><div><i>02</i><span><strong>Search within your clinic</strong><small>Tenant and clinic filters apply on retrieval.</small></span></div><div><i>03</i><span><strong>Cite in agent output</strong><small>Relevant source references stay attached.</small></span></div></div>
          <div className="kb-pipeline-note"><Clock3 size={13}/> Documents marked processing may take a moment to become searchable.</div>
        </Card>
      </aside>
    </div>
  </div>
}
