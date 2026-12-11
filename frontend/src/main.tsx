import React from 'react'
import ReactDOM from 'react-dom/client'
import { App } from '@/App'
import './index.css'

const elemento = document.getElementById('root')
if (!elemento) throw new Error('Elemento #root não encontrado.')

ReactDOM.createRoot(elemento).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
