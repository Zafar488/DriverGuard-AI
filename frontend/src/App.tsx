import React, { useState } from 'react'
import { Navbar } from './components/layout/Navbar'
import { Sidebar, TabType } from './components/layout/Sidebar'
import { OverviewPage } from './pages/OverviewPage'
import { CockpitPage } from './pages/CockpitPage'
import { CrashSensePage } from './pages/CrashSensePage'
import { SafeTracePage } from './pages/SafeTracePage'
import { EmergencyPage } from './pages/EmergencyPage'
import { ReportsPage } from './pages/ReportsPage'
import { CopilotWidget } from './components/copilot/CopilotWidget'
import { RestStopModal } from './components/copilot/RestStopModal'

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<TabType>('overview')
  const [isCopilotOpen, setIsCopilotOpen] = useState<boolean>(false)
  const [isPOIOpen, setIsPOIOpen] = useState<boolean>(false)

  return (
    <div className="min-h-screen bg-[#060814] text-slate-100 flex flex-col font-sans selection:bg-cyan-500/30 selection:text-cyan-200">
      {/* Top Enterprise Navbar */}
      <Navbar />

      {/* Main Workspace Layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Navigation Sidebar */}
        <Sidebar
          currentTab={currentTab}
          onSelectTab={setCurrentTab}
          onOpenCopilot={() => setIsCopilotOpen(true)}
          onOpenPOI={() => setIsPOIOpen(true)}
        />

        {/* Tab Page Content */}
        <main className="flex-1 overflow-y-auto p-6 bg-[#070a18]/70">
          <div className="max-w-7xl mx-auto">
            {currentTab === 'overview' && (
              <OverviewPage
                onSelectTab={setCurrentTab}
                onOpenCopilot={() => setIsCopilotOpen(true)}
                onOpenPOI={() => setIsPOIOpen(true)}
              />
            )}
            {currentTab === 'cockpit' && <CockpitPage />}
            {currentTab === 'crashsense' && <CrashSensePage />}
            {currentTab === 'safetrace' && <SafeTracePage />}
            {currentTab === 'emergency' && <EmergencyPage />}
            {currentTab === 'reports' && <ReportsPage />}
          </div>
        </main>
      </div>

      {/* AI Voice Copilot Sliding Panel */}
      <CopilotWidget isOpen={isCopilotOpen} onClose={() => setIsCopilotOpen(false)} />

      {/* Smart Rest Stop & POI Modal */}
      <RestStopModal isOpen={isPOIOpen} onClose={() => setIsPOIOpen(false)} />
    </div>
  )
}

export default App
