import { Button, Form, Input, Modal, Switch, Table, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { adminApi } from "../../api/admin";

interface EntityRow { id: number; name: string; code: string; intermediate_approver_enabled: boolean; is_active: boolean }

export default function Entities() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm();

  const { data: entities = [], isLoading } = useQuery({ queryKey: ["admin-entities"], queryFn: adminApi.listEntities });

  const create = async (values: object) => {
    try {
      await adminApi.createEntity(values);
      message.success("Entity created");
      qc.invalidateQueries({ queryKey: ["admin-entities"] });
      setOpen(false);
      form.resetFields();
    } catch {
      message.error("Failed");
    }
  };

  const toggleIntermediate = async (id: number, val: boolean) => {
    await adminApi.updateEntity(id, { intermediate_approver_enabled: val });
    qc.invalidateQueries({ queryKey: ["admin-entities"] });
  };

  const columns = [
    { title: "Name", dataIndex: "name" },
    { title: "Code", dataIndex: "code" },
    { title: "Intermediate Approver", dataIndex: "intermediate_approver_enabled",
      render: (v: boolean, r: EntityRow) => <Switch checked={v} onChange={(val) => toggleIntermediate(r.id, val)} /> },
    { title: "Active", dataIndex: "is_active", render: (v: boolean) => v ? "Yes" : "No" },
  ];

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <Typography.Title level={4}>Entities</Typography.Title>
        <Button type="primary" onClick={() => setOpen(true)}>New Entity</Button>
      </div>
      <Table columns={columns} dataSource={entities} rowKey="id" loading={isLoading} size="small" />

      <Modal open={open} title="Create Entity" onCancel={() => setOpen(false)} onOk={() => form.submit()}>
        <Form form={form} layout="vertical" onFinish={create}>
          <Form.Item name="name" label="Name" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="code" label="Code" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="intermediate_approver_enabled" label="Intermediate Approver" valuePropName="checked" initialValue={true}>
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
