import { useState } from "react";
import { Header } from "@/components/layout/header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { ComponentShowcase } from "@/pages/ComponentShowcase";
import { WorkflowExecutionPage } from "@/pages/WorkflowExecutionPage";

type Page = "home" | "showcase" | "execute";

function HomePage({ onNavigate }: { onNavigate: (page: Page) => void }) {
  return (
    <div className="container mx-auto p-4">
      <Card className="max-w-2xl mx-auto mt-8">
        <CardHeader>
          <CardTitle>Workflow Engine Web UI</CardTitle>
          <CardDescription>
            Start and manage AI-powered workflow executions
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-muted-foreground">
            The web interface is ready for development. Available features:
          </p>
          <ul className="list-disc list-inside text-sm text-muted-foreground space-y-1">
            <li>SSE streaming hooks for real-time updates</li>
            <li>Workflow execution state management</li>
            <li>Multiple interaction component variants</li>
            <li>Dark mode with system preference</li>
          </ul>
          <div className="pt-4 flex gap-2">
            <Button onClick={() => onNavigate("execute")}>
              Start Workflow
            </Button>
            <Button variant="outline" onClick={() => onNavigate("showcase")}>
              View Component Showcase
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function App() {
  const [currentPage, setCurrentPage] = useState<Page>("home");

  return (
    <div className="min-h-screen bg-background">
      <Header
        showBackButton={currentPage !== "home"}
        onBack={() => setCurrentPage("home")}
      />
      <main>
        {currentPage === "home" && <HomePage onNavigate={setCurrentPage} />}
        {currentPage === "showcase" && <ComponentShowcase />}
        {currentPage === "execute" && <WorkflowExecutionPage />}
      </main>
    </div>
  );
}

export default App;
