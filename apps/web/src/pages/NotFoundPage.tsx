import { Button } from "@contexture/ui";
import { useNavigate } from "react-router";
import { zh } from "../i18n/zh-CN";

/** 页面不存在（042 FR-014）：保留外壳，提供“返回首页”和“去探索” */
export function NotFoundPage() {
  const navigate = useNavigate();
  return (
    <section className="ctx-page-state not-found" data-state="not_found">
      <h1>{zh.notFound}</h1>
      <p>{zh.missingDescription}</p>
      <div className="not-found-actions">
        <Button variant="secondary" onClick={() => navigate("/home")}>
          {zh.home}
        </Button>
        <Button variant="secondary" onClick={() => navigate("/assets")}>
          {zh.shell.goExplore}
        </Button>
      </div>
    </section>
  );
}
