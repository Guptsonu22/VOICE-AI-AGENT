import { useCallback, useEffect, useState } from "react";
import { Sidebar } from "./components/Sidebar";
import { CallingSimulatorPage } from "./pages/CallingSimulatorPage";
import { DetailCollectionPage } from "./pages/DetailCollectionPage";
import { HumanHandoffPage } from "./pages/HumanHandoffPage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { OverviewPage } from "./pages/OverviewPage";
import { RagKnowledgePage } from "./pages/RagKnowledgePage";
import { TechnicianSchedulePage } from "./pages/TechnicianSchedulePage";
import { api } from "./services/api";
import type {
  Appointment,
  Customer,
  HealthResponse,
  HumanHandoff,
  MonitoringResponse,
  NavTab,
  OverviewStats,
  TechnicianScheduleResponse,
} from "./types";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [selectedCustomerId, setSelectedCustomerId] = useState<string>("C001");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [scheduleData, setScheduleData] = useState<TechnicianScheduleResponse | null>(null);
  const [handoffs, setHandoffs] = useState<HumanHandoff[]>([]);
  const [monitoring, setMonitoring] = useState<MonitoringResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [resetting, setResetting] = useState(false);
  const [bannerError, setBannerError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      setBannerError(null);
      const [h, ov, appts, custs, sched, hh, mon] = await Promise.all([
        api.getHealth(),
        api.getOverview(),
        api.getAppointments(),
        api.getCustomers(),
        api.getTechnicianSchedules(),
        api.getHandoffs(),
        api.getMonitoringLogs(),
      ]);
      setHealth(h);
      setOverview(ov);
      setAppointments(appts);
      setCustomers(custs);
      setScheduleData(sched);
      setHandoffs(hh.handoffs);
      setMonitoring(mon);
    } catch (e) {
      setBannerError(
        e instanceof Error
          ? `Backend connection error: ${e.message}`
          : "Unable to reach FastAPI backend at /api"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleResetDemo = async () => {
    setResetting(true);
    try {
      await api.resetDemoData();
      setSelectedCustomerId("C001");
      await loadAll();
    } catch (e) {
      setBannerError(e instanceof Error ? e.message : "Reset failed");
    } finally {
      setResetting(false);
    }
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
            onDataMutated={() => void loadAll()}
          />
        )}

        {activeTab === "handoffs" && (
          <HumanHandoffPage
            handoffs={handoffs}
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
            onRefresh={() => void loadAll()}
          />
        )}
      </main>
    </div>
  );
}

export default App;
