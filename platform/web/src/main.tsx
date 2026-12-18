import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import 'material-symbols/outlined.css'
import '@fontsource/roboto/400.css'
import '@fontsource/roboto/500.css'
import './styles.css'
import { AppProvider, Sidebar } from './components/Shell'
import Projects from './pages/Projects'
import Overview from './pages/Overview'
import Development from './pages/Development'
import Files from './pages/Files'
import ProjectSettings from './pages/ProjectSettings'
import Tasks from './pages/Tasks'
import { Agents, Profiles } from './pages/Library'
import SetupCheck from './pages/SetupCheck'
import Admin from './pages/Admin'

function App() {
  return <AppProvider>
    <div className="app">
      <Sidebar />
      <Routes>
        <Route path="/" element={<Projects />} />
        <Route path="/tasks" element={<Tasks />} />
        <Route path="/p/:pid" element={<Overview />} />
        <Route path="/p/:pid/dev" element={<Development />} />
        <Route path="/p/:pid/files" element={<Files />} />
        <Route path="/p/:pid/settings" element={<ProjectSettings />} />
        <Route path="/agents" element={<Agents />} />
        <Route path="/profiles" element={<Profiles />} />
        <Route path="/setup" element={<SetupCheck />} />
        <Route path="/admin" element={<Admin />} />
        <Route path="*" element={<Projects />} />
      </Routes>
    </div>
  </AppProvider>
}

ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><BrowserRouter><App /></BrowserRouter></React.StrictMode>)
