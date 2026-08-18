import React from 'react';
import ReactDOM from 'react-dom/client';
import { ClerkProvider } from '@clerk/clerk-react';
import App from './App.jsx';
import AuthGuard from './components/AuthGuard.jsx';
import LocalAuthGuard from './components/LocalAuthGuard.jsx';
import './index.css';

const CLERK_PUBLISHABLE_KEY = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY || "";

const app = CLERK_PUBLISHABLE_KEY ? (
  <ClerkProvider publishableKey={CLERK_PUBLISHABLE_KEY} afterSignOutUrl="/">
    <AuthGuard><App /></AuthGuard>
  </ClerkProvider>
) : (
  <LocalAuthGuard><App /></LocalAuthGuard>
);

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>{app}</React.StrictMode>
);
