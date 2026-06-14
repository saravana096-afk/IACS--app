import { Button, Col, Form, Input, Modal, Row, Select, Table, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { adminApi } from "../../api/admin";

export default function OrgStructure() {
  const qc = useQueryClient();
  const [sectorOpen, setSectorOpen] = useState(false);
  const [deptOpen, setDeptOpen] = useState(false);
  const [sectionOpen, setSectionOpen] = useState(false);
  const [sectorForm] = Form.useForm();
  const [deptForm] = Form.useForm();
  const [sectionForm] = Form.useForm();

  const { data: sectors = [] } = useQuery({ queryKey: ["admin-sectors"], queryFn: adminApi.listSectors });
  const { data: depts = [] } = useQuery({ queryKey: ["admin-departments"], queryFn: adminApi.listDepartments });
  const { data: sections = [] } = useQuery({ queryKey: ["admin-sections"], queryFn: adminApi.listSections });

  const createSector = async (v: object) => { await adminApi.createSector(v); qc.invalidateQueries({ queryKey: ["admin-sectors"] }); setSectorOpen(false); sectorForm.resetFields(); };
  const createDept = async (v: object) => { await adminApi.createDepartment(v); qc.invalidateQueries({ queryKey: ["admin-departments"] }); setDeptOpen(false); deptForm.resetFields(); };
  const createSection = async (v: object) => { await adminApi.createSection(v); qc.invalidateQueries({ queryKey: ["admin-sections"] }); setSectionOpen(false); sectionForm.resetFields(); };

  return (
    <Row gutter={16}>
      <Col span={8}>
        <div style={{ display: "flex", justifyContent: "space-between" }}><Typography.Title level={5}>Sectors</Typography.Title><Button size="small" onClick={() => setSectorOpen(true)}>+</Button></div>
        <Table dataSource={sectors} rowKey="id" size="small" columns={[{ title: "Name", dataIndex: "name" }]} />
        <Modal open={sectorOpen} title="New Sector" onCancel={() => setSectorOpen(false)} onOk={() => sectorForm.submit()}>
          <Form form={sectorForm} onFinish={createSector}><Form.Item name="name" label="Name" rules={[{ required: true }]}><Input /></Form.Item></Form>
        </Modal>
      </Col>
      <Col span={8}>
        <div style={{ display: "flex", justifyContent: "space-between" }}><Typography.Title level={5}>Departments</Typography.Title><Button size="small" onClick={() => setDeptOpen(true)}>+</Button></div>
        <Table dataSource={depts} rowKey="id" size="small" columns={[{ title: "Name", dataIndex: "name" }]} />
        <Modal open={deptOpen} title="New Department" onCancel={() => setDeptOpen(false)} onOk={() => deptForm.submit()}>
          <Form form={deptForm} onFinish={createDept}>
            <Form.Item name="name" label="Name" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item name="sector_id" label="Sector" rules={[{ required: true }]}>
              <Select options={(sectors as { id: number; name: string }[]).map((s) => ({ label: s.name, value: s.id }))} />
            </Form.Item>
          </Form>
        </Modal>
      </Col>
      <Col span={8}>
        <div style={{ display: "flex", justifyContent: "space-between" }}><Typography.Title level={5}>Sections</Typography.Title><Button size="small" onClick={() => setSectionOpen(true)}>+</Button></div>
        <Table dataSource={sections} rowKey="id" size="small" columns={[{ title: "Name", dataIndex: "name" }]} />
        <Modal open={sectionOpen} title="New Section" onCancel={() => setSectionOpen(false)} onOk={() => sectionForm.submit()}>
          <Form form={sectionForm} onFinish={createSection}>
            <Form.Item name="name" label="Name" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item name="department_id" label="Department" rules={[{ required: true }]}>
              <Select options={(depts as { id: number; name: string }[]).map((d) => ({ label: d.name, value: d.id }))} />
            </Form.Item>
          </Form>
        </Modal>
      </Col>
    </Row>
  );
}
