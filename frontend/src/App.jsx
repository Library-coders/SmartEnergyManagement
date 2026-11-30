import { useEffect, useState } from 'react'
import {
  Activity,
  BarChart3,
  FileText,
  Leaf,
  LayoutDashboard,
  LineChart,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  ShieldAlert,
  Sun,
} from 'lucide-react'
import {
  BrowserRouter,
  NavLink,
  Outlet,
  Route,
  Routes,
} from 'react-router-dom'

import Benchmark from './pages/Benchmark.jsx'
import CarbonTracker from './pages/CarbonTracker.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Forecast from './pages/Forecast.jsx'
import Renewable from './pages/Renewable.jsx'
import Reports from './pages/Reports.jsx'
import Simulation from './pages/Simulation.jsx'
import StressTest from './pages/StressTest.jsx'

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/simulation', label: 'Simulation', icon: Activity },
  { to: '/forecast', label: 'Forecast', icon: LineChart },
  { to: '/renewable', label: 'Renewable', icon: Leaf },
  { to: '/benchmark', label: 'Benchmark', icon: BarChart3 },
  { to: '/stress-test', label: 'Stress Test', icon: ShieldAlert },
  { to: '/carbon', label: 'Carbon', icon: Leaf },
  { to: '/reports', label: 'Reports', icon: FileText },
]

function getInitialTheme() {
  if (typeof window === 'undefined') {
    return 'dark'
  }

  const storedTheme = window.localStorage.getItem('theme')

  return storedTheme === 'light' ? 'light' : 'dark'
}

function AppShell() {
  const [theme, setTheme] = useState(getInitialTheme)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    window.localStorage.setItem('theme', theme)
  }, [theme])

  const ThemeIcon = theme === 'dark' ? Sun : Moon
  const MobileIcon = mobileNavOpen ? PanelLeftClose : PanelLeftOpen

  return (
    <div className="app-shell">
      <div
        className={`sidebar-backdrop ${mobileNavOpen ? 'is-open' : ''}`}
        onClick={() => setMobileNavOpen(false)}
        aria-hidden="true"
      />

      <aside className={`sidebar ${mobileNavOpen ? 'is-open' : ''}`}>
        <div className="brand-row">
          <div className="brand-mark">SG</div>
          <div>
            <p className="brand-eyebrow">SmartGrid</p>
            <h2>City Energy Management</h2>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Primary">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `nav-link ${isActive ? 'is-active' : ''}`
              }
              onClick={() => setMobileNavOpen(false)}
            >
              <Icon size={18} strokeWidth={2.2} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <button
          type="button"
          className="theme-toggle sidebar-theme-toggle"
          onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
        >
          <ThemeIcon size={18} strokeWidth={2.2} />
          <span>{theme === 'dark' ? 'Light mode' : 'Dark mode'}</span>
        </button>
      </aside>

      <div className="content-shell">
        <header className="topbar">
          <button
            type="button"
            className="icon-button mobile-nav-trigger"
            onClick={() => setMobileNavOpen(true)}
            aria-label="Open navigation"
          >
            <Menu size={20} strokeWidth={2.4} />
          </button>

          <div>
            <p className="topbar-kicker">Smart Energy Operations</p>
            <h1>SmartGrid Control Center</h1>
          </div>

          <button
            type="button"
            className="theme-toggle topbar-theme-toggle"
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
          >
            <ThemeIcon size={18} strokeWidth={2.2} />
            <span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
          </button>

          <button
            type="button"
            className="icon-button desktop-nav-toggle"
            onClick={() => setMobileNavOpen((value) => !value)}
            aria-label={mobileNavOpen ? 'Close navigation' : 'Open navigation'}
          >
            <MobileIcon size={20} strokeWidth={2.4} />
          </button>
        </header>

        <main className="page-frame">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/simulation" element={<Simulation />} />
          <Route path="/forecast" element={<Forecast />} />
          <Route path="/renewable" element={<Renewable />} />
          <Route path="/benchmark" element={<Benchmark />} />
          <Route path="/stress-test" element={<StressTest />} />
          <Route path="/carbon" element={<CarbonTracker />} />
          <Route path="/reports" element={<Reports />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}

export default App
