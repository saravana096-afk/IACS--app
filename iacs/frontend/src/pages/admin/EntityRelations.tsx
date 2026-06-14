import { Button, Form, Modal, Select, Table, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { adminApi } from "../../api/admin";
import { referenceApi } from "../../api/reference";

interface RelRow { id: number; entity_id: number; target_department_id: number }

export default function EntityRelations() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm();

  const { data: relations = [], isLoading } = useQuery({ queryKey: ["admin-relations"], queryFn: adminApi.listEntityRelations });
  const { data: entities = [] } = useQuery({ queryKey: ["ref-entities"], queryFn: referenceApi.entities });
  const { data: depts = [] } = useQuery({ queryKey: ["ref-departments"], queryFn: referenceApi.departments });

  const create = async (v: object) => {
    try {
      await adminApi.createEntityRelation(v);
      message.success("Relation created");
      qc.invalidateQueries({ queryKey: ["admin-relations"] });
      setOpen(false);
      form.resetFields();
    } catch { message.error("Failed"); }
  };

  const del = async (id: number) => {
    await adminApi.deleteEntityRelation(id);
    qc.invalidateQueries({ queryKey: ["admin-relations"] });
  };

  const entityName = (id: number) => (entities as { id: number; name: string }[]).find((e) => e.id === id)?.name ?? id;
  const deptName = (id: number) => (depts as { id: number; name: string }[]).find((d) => d.id === id)?.name ?? id;

  const columns = [
    { title: "Entity", dataIndex: "entity_id", render: entityName },
    { title: "→ Department", dataIndex: "target_department_id", render: deptName },
    { title: "", render: (_: unknown, r: RelRow) => <Button size="small" danger onClick={() => del(r.id)}>Delete</Button> },
  ];

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <Typography.Title level={4}>Entity → ADEO Routing</Typography.Title>
        <Button type="primary" onClick={() => setOpen(true)}>New Mapping</Button>
      </div>
      <Table columns={columns} dataSource={relations} rowKey="id" loading={isLoading} size="small" />
      <Modal open={open} title="New Entity Relation" onCancel={() => setOpen(false)} onOk={() => form.submit()}>
        <Form form={form} layout="vertical" onFinish={create}>
          <Form.Item name="entity_id" label="Entity" rules={[{ required: true }]}>
            <Select options={(entities as { id: number; name: string }[]).map((e) => ({ label: e.name, value: e.id }))} />
          </Form.Item>
          <Form.Item name="target_department_id" label="Department" rules={[{ required: true }]}>
            <Select options={(depts as { id: number; name: string }[]).map((d) => ({ label: d.name, value: d.id }))} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
