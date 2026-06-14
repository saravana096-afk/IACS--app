import { Button, Card, Form, Input, message, Typography } from "antd";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { casesApi } from "../../api/cases";

export default function CreateCase() {
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const [form] = Form.useForm();

  const submit = async (values: { request_name: string; description: string }) => {
    setLoading(true);
    try {
      const c = await casesApi.create(values);
      message.success(`Case ${c.reference_no} created`);
      navigate(`/cases/${c.id}`);
    } catch {
      message.error("Failed to create case");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card title={<Typography.Title level={4}>New Entity Request</Typography.Title>} style={{ maxWidth: 600, margin: "0 auto" }}>
      <Form form={form} layout="vertical" onFinish={submit}>
        <Form.Item name="request_name" label="Request Name" rules={[{ required: true }]}>
          <Input placeholder="Brief title of the request" />
        </Form.Item>
        <Form.Item name="description" label="Description" rules={[{ required: true }]}>
          <Input.TextArea rows={5} placeholder="Describe the request in detail" />
        </Form.Item>
        <Button type="primary" htmlType="submit" loading={loading}>Submit</Button>
      </Form>
    </Card>
  );
}
