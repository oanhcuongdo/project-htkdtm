import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App.jsx';
import { AuthProvider } from './auth/AuthContext.jsx';
import { HotelDataProvider } from './data/HotelDataProvider.jsx';
import './styles.css';
import './auth.css';
import './darkmode.css';
import { applyTheme, getInitialTheme } from './services/theme.js';

applyTheme(getInitialTheme());

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <HotelDataProvider>
          <App />
        </HotelDataProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
