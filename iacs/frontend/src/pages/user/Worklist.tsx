import { message, Typography } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { tasksApi } from "../../api/tasks";
import WorkbasketTable from "../../components/WorkbasketTable";

export default function Worklist() {
  const qc = useQueryClient();
  const { data = [], isLoading } = useQuery({
    queryKey: ["worklist"],
    queryFn: tasksApi.worklist,
    refetchInterval: 30_000,
  });

  const release = async (taskId: string) => {
    try {
      await tasksApi.release(taskId);
      message.success("Task released back to workbasket");
      qc.invalidateQueries({ queryKey: ["workbasket"] });
      qc.invalidateQueries({ queryKey: ["worklist"] });
    } catch {
      message.error("Failed to release task");
    }
  };

  return (
    <>
      <Typography.Title level={3}>My Worklist</Typography.Title>
      <Typography.Text type="secondary">Tasks you have claimed</Typography.Text>
      <div style={{ marginTop: 16 }}>
        <WorkbasketTable tasks={data} loading={isLoading} onRelease={release} />
      </div>
    </>
  );
}
