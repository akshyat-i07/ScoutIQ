import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { App } from './App'
import { ComparisonProvider } from './state'
import './styles.css'
import './workspace.css'

const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 30_000 } } })

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter><ComparisonProvider><App /></ComparisonProvider></BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
