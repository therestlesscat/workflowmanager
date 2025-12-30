import { useState, useEffect, useCallback } from "react";
import { Header } from "@/components/layout/header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Loader2 } from "lucide-react";
import { ComponentShowcase } from "@/pages/ComponentShowcase";
import { WorkflowExecutionPage } from "@/pages/WorkflowExecutionPage";
import { LoginPage } from "@/pages/LoginPage";
import { api } from "@/lib/api";

type Page = "home" | "showcase" | "execute";

interface User {
  user_id: string;
  email: string;
  username: string;
}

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
  const [user, setUser] = useState<User | null>(null);
  const [isCheckingAuth, setIsCheckingAuth] = useState(true);

  // Check if user is already logged in on mount
  useEffect(() => {
    const checkAuth = async () => {
      try {
        const currentUser = await api.getCurrentUser();
        setUser(currentUser);
      } catch {
        // Not logged in or token expired
        setUser(null);
      } finally {
        setIsCheckingAuth(false);
      }
    };
    checkAuth();
  }, []);

  const handleLoginSuccess = useCallback((loggedInUser: User) => {
    setUser(loggedInUser);
  }, []);

  const handleLogout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      // Ignore errors - we'll clear local state anyway
    }
    setUser(null);
    setCurrentPage("home");
  }, []);

  // Show loading while checking auth
  if (isCheckingAuth) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Show login page if not authenticated
  if (!user) {
    return <LoginPage onLoginSuccess={handleLoginSuccess} />;
  }

  // Authenticated - show main app
  return (
    <div className="min-h-screen bg-background">
      <Header
        showBackButton={currentPage !== "home"}
        onBack={() => setCurrentPage("home")}
        user={user}
        onLogout={handleLogout}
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
