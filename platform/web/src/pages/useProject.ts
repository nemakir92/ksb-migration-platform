import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, Project } from '../api'
import { useApp } from '../components/Shell'

/** Loads the project from the URL, keeps it open in the navigation, and polls while anything runs. */
export function useProject() {
  const { pid = '' } = useParams()
  const { setOpenProjectId, openProject, refreshTasks } = useApp()
  const [project, setProject] = useState<Project | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => api.get<Project>(`/api/projects/${pid}`).then(p => { setProject(p); setError(null) })
    .catch(e => setError(String(e.message))), [pid])
  useEffect(() => { if (openProject?.id !== pid) setOpenProjectId(pid) }, [pid])
  useEffect(() => { load(); const i = setInterval(() => { load(); refreshTasks() }, 3000); return () => clearInterval(i) }, [load])
  return { pid, project, error, reload: load }
}
