import { Monitor } from "lucide-react";

export const PreviewPanel = () => {
  return (
    <div className="flex flex-col h-full bg-[hsl(var(--preview-bg))]">
      {/* Preview area */}
      <div className="flex-1 flex items-center justify-center p-6">
        <div className="bg-card rounded-lg shadow-lg border border-border w-full h-full flex items-center justify-center">
          <div className="text-center text-muted-foreground">
            <Monitor className="w-16 h-16 mx-auto mb-4 opacity-20" />
            <p className="text-sm font-medium">Preview</p>
            <p className="text-xs mt-1 opacity-60">
              Your UI will appear here
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
