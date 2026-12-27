import { useState } from "react";
import { Sidebar } from "./components/Sidebar";
import { useDashboardData } from "./hooks/useDashboardData";
import { CallingSimulatorPage } from "./pages/CallingSimulatorPage";
import { DetailCollectionPage } from "./pages/DetailCollectionPage";
import { HumanHandoffPage } from "./pages/HumanHandoffPage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { OverviewPage } from "./pages/OverviewPage";
import { RagKnowledgePage } from "./pages/RagKnowledgePage";
import { TechnicianSchedulePage } from "./pages/TechnicianSchedulePage";
import type { NavTab } from "./types";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [selectedCustomerId, setSelectedCustomerId] = useState<string>("C001");
  const {
    health,
    overview,
    appointments,
    customers,
    scheduleData,
    handoffs,
    monitoring,
    loading,
    resetting,
    bannerError,
    loadAll,
    resetDemo,
  } = useDashboardData();

  const handleResetDemo = async () => {
    const ok = await resetDemo();
    if (ok) setSelectedCustomerId("C001");
  };

  const handleNavigate = (tab: NavTab, customerId?: string) => {
    if (customerId) setSelectedCustomerId(customerId);
    setActiveTab(tab);
  };

  const openHandoffsCount = handoffs.filter(
    (h) => h.review_status === "pending" || h.review_status === "in_review"
  ).length;

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-canvas text-ink">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        onResetDemo={() => void handleResetDemo()}
        resetting={resetting}
        health={health}
        openHandoffsCount={openHandoffsCount}
      />

      <main className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 overflow-y-auto">
        {bannerError && (
          <div className="mb-5 p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-sm flex items-center justify-between">
            <span>{bannerError}</span>
            <button
              onClick={() => void loadAll()}
              className="px-3 py-1 rounded bg-red-600 text-white text-xs font-medium"
            >
              Retry
            </button>
          </div>
        )}

        {activeTab === "overview" && (
          <OverviewPage
            overview={overview}
            appointments={appointments}
            loading={loading}
            onNavigate={handleNavigate}
          />
        )}

        {activeTab === "calling" && (
          <CallingSimulatorPage
            appointments={appointments}
            selectedCustomerId={selectedCustomerId}
            onSelectCustomer={setSelectedCustomerId}
            onDataMutated={() => void loadAll()}
            onNavigate={handleNavigate}
          />
        )}

        {activeTab === "details" && (
          <DetailCollectionPage
            appointments={appointments}
            selectedCustomerId={selectedCustomerId}
            onSelectCustomer={setSelectedCustomerId}
            onDataMutated={() => void loadAll()}
          />
        )}

        {activeTab === "schedule" && (
          <TechnicianSchedulePage
            scheduleData={scheduleData}
            loading={loading}
            onDataMutated={() => void loadAll()}
          />
        )}

        {activeTab === "handoffs" && (
          <HumanHandoffPage
            handoffs={handoffs}
            loading={loading}
            onDataMutated={() => void loadAll()}
          />
        )}

        {activeTab === "rag" && (
          <RagKnowledgePage
            customers={customers}
            onDataMutated={() => void loadAll()}
          />
        )}

        {activeTab === "monitoring" && (
          <MonitoringPage
            health={health}
            monitoring={monitoring}
            loading={loading}
            onRefresh={() => loadAll()}
          />
        )}
      </main>
    </div>
  );
}

export default App;
