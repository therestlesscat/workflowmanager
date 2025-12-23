import { Header } from "@/components/layout/header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

function App() {
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="container mx-auto p-4">
        <Card className="max-w-2xl mx-auto mt-8">
          <CardHeader>
            <CardTitle>Workflow Engine Web UI</CardTitle>
            <CardDescription>
              Start and manage AI-powered workflow executions
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-muted-foreground">
              The web interface is ready for development. Next steps:
            </p>
            <ul className="list-disc list-inside text-sm text-muted-foreground space-y-1">
              <li>Implement workflow start form</li>
              <li>Build interaction components</li>
              <li>Add SSE streaming for real-time updates</li>
              <li>Create progress visualization</li>
            </ul>
            <div className="pt-4">
              <Button disabled>
                Start Workflow (Coming Soon)
              </Button>
            </div>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}

export default App;
