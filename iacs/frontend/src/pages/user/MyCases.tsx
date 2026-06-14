import { Table, Typography } from "antd";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { casesApi, type CaseOut } from "../../api/cases";
import CaseStatusBadge from "../../components/CaseStatusBadge";
import dayjs from "dayjs";

export default function MyCases() {
  const { data = [], isLoading } = useQuery({
    queryKey: ["cases"],
    queryFn: casesApi.list,
  });

  const columns = [
    { title: "Ref", dataIndex: "reference_no", render: (v: string, r: CaseOut) => <Link to={`/cases/${r.id}`}>{v}</Link> },
    { title: "Name", dataIndex: "request_name" },
    { title: "Stage", dataIndex: "current_stage", render: (v: string) => <CaseStatusBadge stage={v} /> },
    { title: "Created", dataIndex: "created_at", render: (v: string) => dayjs(v).format("DD MMM YYYY") },
  ];

  return (
    <>
      <Typography.Title level={3}>Cases</Typography.Title>
      <Table columns={columns} dataSource={data} rowKey="id" loading={isLoading} size="small" />
    </>
  );
}
