import { Button, Space, Table } from "antd";
import { Link } from "react-router-dom";
import type { TaskOut } from "../api/tasks";
import CaseStatusBadge from "./CaseStatusBadge";

interface Props {
  tasks: TaskOut[];
  loading: boolean;
  onClaim?: (taskId: string) => void;
  onRelease?: (taskId: string) => void;
}

export default function WorkbasketTable({ tasks, loading, onClaim, onRelease }: Props) {
  const columns = [
    { title: "Ref", dataIndex: "reference_no", key: "ref", render: (v: string, r: TaskOut) => <Link to={`/cases/${r.case_id}`}>{v}</Link> },
    { title: "Name", dataIndex: "request_name", key: "name" },
    { title: "Stage", dataIndex: "current_stage", key: "stage", render: (v: string) => <CaseStatusBadge stage={v} /> },
    { title: "Task", dataIndex: "task_name", key: "task" },
    {
      title: "Action",
      key: "action",
      render: (_: unknown, r: TaskOut) => (
        <Space>
          {onClaim && <Button size="small" type="primary" onClick={() => onClaim(r.task_id)}>Claim</Button>}
          {onRelease && <Button size="small" onClick={() => onRelease(r.task_id)}>Release</Button>}
          <Link to={`/cases/${r.case_id}`}><Button size="small">View</Button></Link>
        </Space>
      ),
    },
  ];
  return <Table columns={columns} dataSource={tasks} rowKey="task_id" loading={loading} size="small" />;
}
