import React, { useState, useEffect, useCallback } from 'react';
import Navbar from './components/Navbar.jsx';
import ExecutiveCockpit from './components/ExecutiveCockpit.jsx';
import AgentsStudio from './components/AgentsStudio.jsx';
import PortfolioMatrix from './components/PortfolioMatrix.jsx';
import ProjectDeliveryStudio from './components/ProjectDeliveryStudio.jsx';
import KnowledgeExplorer from './components/KnowledgeExplorer.jsx';
import GovernanceVault from './components/GovernanceVault.jsx';
import AIAdvisorChat from './components/AIAdvisorChat.jsx';
import ProjectModal from './components/ProjectModal.jsx';
import { authFetch, clearAuthSession, getAuthUser } from './api.js';

export default function App() {
  const [activeTab, setActiveTab] = useState('cockpit');
  const [summary, setSummary] = useState({});
  const [projects, setProjects] = useState([]);
  const [selectedProject, setSelectedProject] = useState(null);
  const [activeDeliveryProjectId, setActiveDeliveryProjectId] = useState('');
  const [isScanning, setIsScanning] = useState(false);
  const currentUser = getAuthUser();

  const fetchPortfolioData = useCallback(async () => {
    try {
      const [sumRes, projRes] = await Promise.all([
        authFetch('/api/v1/portfolio/summary'),
        authFetch('/api/v1/projects')
      ]);

      if (sumRes.ok) {
        const sumData = await sumRes.json();
        setSummary(sumData);
      }
      if (projRes.ok) {
        const projData = await projRes.json();
        setProjects(projData);
      }
    } catch (e) {
      console.error("Failed fetching portfolio data:", e);
    }
  }, []);

  useEffect(() => {
    fetchPortfolioData();

    const handleAuthSuccess = () => {
      fetchPortfolioData();
    };

    window.addEventListener('aios-auth-success', handleAuthSuccess);
    window.addEventListener('focus', fetchPortfolioData);

    return () => {
      window.removeEventListener('aios-auth-success', handleAuthSuccess);
      window.removeEventListener('focus', fetchPortfolioData);
    };
  }, [fetchPortfolioData]);

  // Re-fetch when switching back to portfolio tab
  useEffect(() => {
    if (activeTab === 'portfolio') {
      fetchPortfolioData();
    }
  }, [activeTab, fetchPortfolioData]);

  const handleScanWorkspace = async () => {
    setIsScanning(true);
    try {
      const res = await authFetch('/api/v1/projects/scan', { method: 'POST' });
      if (res.ok) {
        await fetchPortfolioData();
      }
    } catch (e) {
      console.error("Scan failed:", e);
    } finally {
      setIsScanning(false);
    }
  };

  const handleUpdateStatus = async (projectId, newStatus) => {
    try {
      const res = await authFetch(`/api/v1/projects/${projectId}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus })
      });
      if (res.ok) {
        await fetchPortfolioData();
        if (selectedProject && selectedProject.id === projectId) {
          setSelectedProject({ ...selectedProject, status: newStatus });
        }
      }
    } catch (e) {
      console.error("Status update failed:", e);
    }
  };

  const handleOpenInDelivery = (projectId) => {
    setActiveDeliveryProjectId(projectId);
    setActiveTab('delivery');
    setSelectedProject(null);
  };

  const handleLogout = () => {
    clearAuthSession();
    window.location.reload();
  };

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100 flex flex-col font-sans">
      {/* Top Navbar */}
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        summary={summary}
        onScan={handleScanWorkspace}
        isScanning={isScanning}
        onLogout={handleLogout}
        user={currentUser}
      />

      {/* Main Content Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {activeTab === 'cockpit' && (
          <ExecutiveCockpit onNavigateTab={(tab) => setActiveTab(tab)} />
        )}

        {activeTab === 'agents' && (
          <AgentsStudio />
        )}

        {activeTab === 'portfolio' && (
          <PortfolioMatrix
            summary={summary}
            projects={projects}
            onSelectProject={p => setSelectedProject(p)}
            onUpdateStatus={handleUpdateStatus}
          />
        )}

        {activeTab === 'delivery' && (
          <ProjectDeliveryStudio
            activeProjectId={activeDeliveryProjectId}
            onSelectProject={id => setActiveDeliveryProjectId(id)}
          />
        )}

        {activeTab === 'knowledge' && (
          <KnowledgeExplorer />
        )}

        {activeTab === 'governance' && (
          <GovernanceVault />
        )}

        {activeTab === 'advisor' && (
          <AIAdvisorChat />
        )}
      </main>

      {/* Project Deep Dive Drawer / Modal */}
      <ProjectModal
        project={selectedProject}
        onClose={() => setSelectedProject(null)}
        onUpdateStatus={handleUpdateStatus}
        onOpenDelivery={handleOpenInDelivery}
      />
    </div>
  );
}
