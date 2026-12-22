import { useEffect } from 'react'
import { Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Activity, Bell, BookOpenCheck, Bot, CalendarDays, ChartNoAxesCombined, Check, ChevronDown, ChevronsUpDown, CircleHelp, ClipboardCheck, Command, FileText, FlaskConical, Gauge, HeartPulse, LayoutDashboard, LogOut, Menu, PanelLeftClose, PanelLeftOpen, Search, Settings2, ShieldCheck, Sparkles, Video, X } from 'lucide-react'
import { useState } from 'react'
import { api } from './services/api'
import { useAuth } from './stores/auth'
import { LoginPage } from './pages/AuthPage'
import { DashboardPage, DirectorPage, AgentsPage, ContentPage, ApprovalsPage, AuditPage, KnowledgePage, AnalyticsPage } from './pages/WorkspacePages'
import { KnowledgeWorkspacePage } from './pages/KnowledgeWorkspacePage'
import { Badge, Button } from './components/ui'

function Protected() {
  const token = useAuth((s) => s.token)
  const { data, isLoading } = useQuery({ queryKey: ['me'], queryFn: api.me, enabled: !!token, retry: false })
  const setClinic = useAuth((s) => s.setClinic)
  useEffect(() => { if (data?.clinic) setClinic(data.clinic) }, [data, setClinic])
  if (!token) return <Navigate to="/login" replace />
  if (isLoading) return <div className="boot-screen"><span className="brand-mark"><HeartPulse size={19}/></span><span>Loading your workspace…</span></div>
  if (!data) return <Navigate to="/login" replace />
  return <Outlet />
}

const navItems = [
  { label: 'Workspace', items: [{ to: '/dashboard', label: 'Overview', icon: LayoutDashboard }, { to: '/director', label: 'AI Director', icon: Sparkles, pill: 'LIVE' }, { to: '/agents', label: 'Agent hub', icon: Bot }] },
  { label: 'Marketing', items: [{ to: '/content', label: 'Content studio', icon: CalendarDays }, { to: '/approvals', label: 'Approvals', icon: ClipboardCheck }, { to: '/research', label: 'Market research', icon: FlaskConical }] },
  { label: 'Insights', items: [{ to: '/analytics', label: 'Analytics', icon: ChartNoAxesCombined }, { to: '/audit', label: 'Audit trail', icon: ShieldCheck }, { to: '/knowledge', label: 'Knowledge base', icon: BookOpenCheck }] },
]

function Shell() {
  const { user, clinic, role, clear } = useAuth()
  const navigate = useNavigate(); const location = useLocation()
  const [collapsed, setCollapsed] = useState(false); const [mobileOpen, setMobileOpen] = useState(false); const [commandOpen, setCommandOpen] = useState(false); const [profileOpen, setProfileOpen] = useState(false)
  const pending = useQuery({ queryKey: ['approvals', 'pending'], queryFn: () => api.approvals('pending') })
  useEffect(() => { setMobileOpen(false) }, [location.pathname])
  useEffect(() => { const listener = (event: KeyboardEvent) => { if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); setCommandOpen((open) => !open) } if (event.key === 'Escape') { setCommandOpen(false); setProfileOpen(false); setMobileOpen(false) } }; window.addEventListener('keydown', listener); return () => window.removeEventListener('keydown', listener) }, [])
  const go = (path: string) => { navigate(path); setCommandOpen(false) }
  return <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
    {mobileOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
    <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''}`}>
      <div className="brand-row"><span className="brand-mark"><HeartPulse size={18} strokeWidth={2.4}/></span>{!collapsed && <span className="brand-word">care<span>pilot</span></span>}<button className="collapse-button" aria-label="Collapse sidebar" onClick={() => setCollapsed(!collapsed)}>{collapsed ? <PanelLeftOpen size={16}/> : <PanelLeftClose size={16}/>}</button></div>
      {!collapsed && <button className="clinic-switcher" onClick={() => go('/settings')}><span className="clinic-avatar">{clinic?.name?.slice(0,1) || 'L'}</span><span className="clinic-switcher-copy"><strong>{clinic?.name || 'Clinic workspace'}</strong><small>{clinic?.location || 'Clinic workspace'}</small></span><ChevronsUpDown size={15} className="muted-icon"/></button>}
      <div className="side-scroll">{navItems.map((group) => <div className="nav-group" key={group.label}><div className="nav-group-label">{!collapsed && group.label}</div>{group.items.map(({to,label,icon:Icon,pill}) => <NavLink key={to} to={to} title={collapsed ? label : undefined} className={({isActive})=>`nav-link ${isActive ? 'active' : ''}`}><Icon size={17}/>{!collapsed && <><span>{label}</span>{pill && <span className="nav-pill">{pill}</span>}</>}</NavLink>)}</div>)}
        {!collapsed && <div className="side-note"><div className="side-note-icon"><Sparkles size={17}/></div><strong>Your AI team is ready</strong><span>Turn a goal into an approval-ready plan.</span><button onClick={()=>go('/director')}>Open AI Director <span>→</span></button></div>}
      </div>
      <div className="sidebar-bottom"><button className="nav-link" title={collapsed ? 'Help center' : undefined}><CircleHelp size={17}/>{!collapsed && <span>Help center</span>}</button><button className="user-card" onClick={()=>setProfileOpen(!profileOpen)}><span className="user-avatar">{user?.full_name?.split(' ').map((s)=>s[0]).join('').slice(0,2) || 'CO'}</span>{!collapsed && <><span className="user-copy"><strong>{user?.full_name || 'Clinic Owner'}</strong><small>{role?.replace('_',' ') || 'owner'}</small></span><ChevronDown size={14}/></>}</button>{profileOpen && <div className="profile-popover"><button onClick={()=>go('/settings')}><Settings2 size={15}/> Workspace settings</button><button onClick={()=>{clear();navigate('/login')}}><LogOut size={15}/> Sign out</button></div>}</div>
    </aside>
    <main className="main-shell"><header className="topbar"><div className="topbar-left"><button className="mobile-menu" onClick={()=>setMobileOpen(true)} aria-label="Open menu"><Menu size={19}/></button><div className="breadcrumbs"><span>Workspace</span><span className="crumb-slash">/</span><strong>{navItems.flatMap((g)=>g.items).find((i)=>i.to===location.pathname)?.label || 'Overview'}</strong></div></div><div className="topbar-actions"><button className="search-trigger" onClick={()=>setCommandOpen(true)}><Search size={15}/><span>Search anything</span><kbd><Command size={11}/> K</kbd></button><button className="icon-button notification-button" aria-label="Notifications" onClick={()=>go('/approvals')}><Bell size={17}/>{(pending.data?.length || 0)>0 && <i/>}</button><span className="topbar-divider"/><Badge tone={clinic?.is_synthetic ? 'amber' : 'green'}>{clinic?.is_synthetic ? 'Synthetic workspace' : 'Live workspace'}</Badge></div></header>
      <div className="page-scroll"><Outlet /></div>
    </main>
    {commandOpen && <div className="command-scrim" onMouseDown={(e)=>e.target===e.currentTarget&&setCommandOpen(false)}><div className="command-modal"><div className="command-search"><Search size={18}/><input autoFocus placeholder="Search pages and actions…" onKeyDown={(e)=>{if(e.key==='Enter')go('/director')}}/><kbd>ESC</kbd></div><div className="command-section">Navigate</div>{navItems.flatMap((g)=>g.items).map((item)=>{const Icon=item.icon;return <button className="command-item" key={item.to} onClick={()=>go(item.to)}><Icon size={17}/><span>{item.label}</span><span className="command-hint">Go to page</span></button>})}<div className="command-footer">CarePilot workspace <span>↑↓ navigate · ↵ select</span></div></div></div>}
  </div>
}

export default function App() {
  return <><Routes><Route path="/login" element={<LoginPage/>}/><Route element={<Protected/>}><Route element={<Shell/>}><Route index element={<Navigate to="/dashboard" replace/>}/><Route path="/dashboard" element={<DashboardPage/>}/><Route path="/director" element={<DirectorPage/>}/><Route path="/agents" element={<AgentsPage/>}/><Route path="/content" element={<ContentPage/>}/><Route path="/approvals" element={<ApprovalsPage/>}/><Route path="/audit" element={<AuditPage/>}/><Route path="/research" element={<KnowledgePage mode="research"/>}/><Route path="/knowledge" element={<KnowledgeWorkspacePage/>}/><Route path="/analytics" element={<AnalyticsPage/>}/><Route path="/settings" element={<AnalyticsPage settings/>}/></Route></Route><Route path="*" element={<Navigate to="/dashboard" replace/>}/></Routes><ToastHost/></>
}

function ToastHost() {
  const [toast, setToast] = useState<{message:string;tone:string}|null>(null)
  useEffect(() => { const handler = (event: Event) => { const detail=(event as CustomEvent).detail; setToast(detail); window.setTimeout(()=>setToast((current)=>current?.message===detail.message?null:current),3600) }; window.addEventListener('carepilot-toast',handler); return ()=>window.removeEventListener('carepilot-toast',handler) }, [])
  return toast ? <div className={`toast-host ${toast.tone}`} role="status"><span>{toast.tone==='error'?<X size={15}/>:<Check size={15}/>}</span>{toast.message}<button onClick={()=>setToast(null)} aria-label="Dismiss"><X size={14}/></button></div> : null
}
