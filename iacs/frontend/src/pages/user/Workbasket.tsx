import { message, Typography } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { tasksApi } from "../../api/tasks";
import WorkbasketTable from "../../components/WorkbasketTable";

export default function Workbasket() {
  const qc = useQueryClient();
  const { data = [], isLoading } = useQuery({
    queryKey: ["workbasket"],
    queryFn: tasksApi.workbasket,
    refetchInterval: 30_000,
  });

  const claim = async (taskId: string) => {
    try {
      await tasksApi.claim(taskId);
      message.success("Task claimed — it's now in your Worklist");
      qc.invalidateQueries({ queryKey: ["workbasket"] });
      qc.invalidateQueries({ queryKey: ["worklist"] });
    } catch {
      message.error("Failed to claim task");
    }
  };

  return (
    <>
      <Typography.Title level={3}>Workbasket</Typography.Title>
      <Typography.Text type="secondary">Unclaimed tasks available for your role</Typography.Text>
      <div style={{ marginTop: 16 }}>
        <WorkbasketTable tasks={data} loading={isLoading} onClaim={claim} />
      </div>
    </>
  );
}
