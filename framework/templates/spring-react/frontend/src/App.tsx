import { Route, Routes } from 'react-router-dom'
import { MeProvider } from './auth/me'
import Layout from './components/Layout'
import Home from './pages/Home'

/** Routes. Each slice adds its pages here, wrapped in <RequireRole> where the Mendix page had role access. */
export default function App() {
  return (
    <MeProvider>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
        </Routes>
      </Layout>
    </MeProvider>
  )
}
