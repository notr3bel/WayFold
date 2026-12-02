import { AdaptiveWorkspaceView } from "@/features/workspace/adaptive-workspace-view";

export default async function WorkflowWorkspacePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <AdaptiveWorkspaceView workflowId={id} />;
}
