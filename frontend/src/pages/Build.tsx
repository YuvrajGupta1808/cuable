import { ChatPanel } from "@/components/chat/ChatPanel";
import { PreviewPanel } from "@/components/preview/PreviewPanel";
import {
    ResizableHandle,
    ResizablePanel,
    ResizablePanelGroup,
} from "@/components/ui/resizable";

const Build = () => {
  return (
    <div className="h-screen w-full overflow-hidden">
      <ResizablePanelGroup direction="horizontal">
        {/* Left Panel - Chat */}
        <ResizablePanel defaultSize={35} minSize={25} maxSize={50}>
          <ChatPanel />
        </ResizablePanel>

        <ResizableHandle withHandle />

        {/* Preview Panel - Right side */}
        <ResizablePanel defaultSize={65}>
          <PreviewPanel />
        </ResizablePanel>
      </ResizablePanelGroup>
    </div>
  );
};

export default Build;
