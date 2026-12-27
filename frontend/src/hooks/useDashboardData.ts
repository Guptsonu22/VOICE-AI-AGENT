import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";
import type {
  Appointment,
  Customer,
  HealthResponse,
  HumanHandoff,
  MonitoringResponse,
  OverviewStats,
  TechnicianScheduleResponse,
} from "../types";

export function useDashboardData() {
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

  const resetDemo = useCallback(async () => {
    setResetting(true);
    try {
      await api.resetDemoData();
      await loadAll();
      return true;
    } catch (e) {
      setBannerError(e instanceof Error ? e.message : "Reset failed");
      return false;
    } finally {
      setResetting(false);
    }
  }, [loadAll]);

  return {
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
  };
}
