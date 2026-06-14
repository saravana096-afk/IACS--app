import { BellOutlined } from "@ant-design/icons";
import { Badge, Button, List, Popover, Typography } from "antd";
import { useEffect, useState } from "react";
import { notificationsApi, type NotificationOut } from "../api/notifications";
import { Link } from "react-router-dom";

export default function NotificationBell() {
  const [items, setItems] = useState<NotificationOut[]>([]);

  const load = async () => {
    try {
      setItems(await notificationsApi.list());
    } catch {
      // silent
    }
  };

  useEffect(() => {
    load();
    const id = setInterval(load, 30_000);
    return () => clearInterval(id);
  }, []);

  const unread = items.filter((n) => !n.is_read).length;

  const markRead = async (id: number) => {
    await notificationsApi.markRead(id);
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
  };

  const content = (
    <div style={{ width: 320, maxHeight: 400, overflowY: "auto" }}>
      {items.length === 0 && <Typography.Text type="secondary">No notifications</Typography.Text>}
      <List
        size="small"
        dataSource={items}
        renderItem={(item) => (
          <List.Item
            style={{ background: item.is_read ? undefined : "#f0f7ff", cursor: "pointer" }}
            onClick={() => markRead(item.id)}
          >
            <Link to={`/cases/${item.case_id}`} style={{ color: "inherit" }}>
              {item.message}
            </Link>
          </List.Item>
        )}
      />
    </div>
  );

  return (
    <Popover content={content} title="Notifications" trigger="click" placement="bottomRight">
      <Badge count={unread} size="small">
        <Button type="text" icon={<BellOutlined />} style={{ color: "#fff" }} />
      </Badge>
    </Popover>
  );
}
