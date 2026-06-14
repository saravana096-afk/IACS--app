import { Button, Form, Input, Modal, Select, Table, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { adminApi } from "../../api/admin";
import { referenceApi } from "../../api/reference";

const ROLES = [
  "entity_user", "first_approver", "intermediate_approver", "entity_head",
  "department_head", "department_analyst", "section_head", "section_analyst",
  "sector_head", "admin",
];

export default function Users() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm();

  const { data: users = [], isLoading } = useQuery({ queryKey: ["admin-users"], queryFn: adminApi.listUsers });
  const { data: entities = [] } = useQuery({ queryKey: ["ref-entities"], queryFn: referenceApi.entities });
  const { data: departments = [] } = useQuery({ queryKey: ["ref-departments"], queryFn: referenceApi.departments });
  const { data: sections = [] } = useQuery({ queryKey: ["ref-sections"], queryFn: referenceApi.sections });
  const { data: sectors = [] } = useQuery({ queryKey: ["ref-sectors"], queryFn: referenceApi.sectors });

  const create = async (values: object) => {
    try {
      await adminApi.createUser(values);
      message.success("User created");
      qc.invalidateQueries({ queryKey: ["admin-users"] });
      setOpen(false);
      form.resetFields();
    } catch {
      message.error("Failed to create user");
    }
  };

  const columns = [
    { title: "Name", dataIndex: "name" },
    { title: "Email", dataIndex: "email" },
    { title: "Role", dataIndex: "role" },
  ];

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <Typography.Title level={4}>Users</Typography.Title>
        <Button type="primary" onClick={() => setOpen(true)}>New User</Button>
      </div>
      <Table columns={columns} dataSource={users} rowKey="id" loading={isLoading} size="small" />

      <Modal open={open} title="Create User" onCancel={() => setOpen(false)} onOk={() => form.submit()}>
        <Form form={form} layout="vertical" onFinish={create}>
          <Form.Item name="username" label="Username" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="name" label="Full Name" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="email" label="Email" rules={[{ required: true, type: "email" }]}><Input /></Form.Item>
          <Form.Item name="password" label="Password" rules={[{ required: true }]}><Input.Password /></Form.Item>
          <Form.Item name="role" label="Role" rules={[{ required: true }]}>
            <Select options={ROLES.map((r) => ({ label: r, value: r }))} />
          </Form.Item>
          <Form.Item name="entity_id" label="Entity">
            <Select allowClear options={(entities as { id: number; name: string }[]).map((e) => ({ label: e.name, value: e.id }))} />
          </Form.Item>
          <Form.Item name="department_id" label="Department">
            <Select allowClear options={(departments as { id: number; name: string }[]).map((d) => ({ label: d.name, value: d.id }))} />
          </Form.Item>
          <Form.Item name="section_id" label="Section">
            <Select allowClear options={(sections as { id: number; name: string }[]).map((s) => ({ label: s.name, value: s.id }))} />
          </Form.Item>
          <Form.Item name="sector_id" label="Sector">
            <Select allowClear options={(sectors as { id: number; name: string }[]).map((s) => ({ label: s.name, value: s.id }))} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
