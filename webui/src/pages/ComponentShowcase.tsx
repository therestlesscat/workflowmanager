/**
 * Component Showcase Page
 *
 * Displays all interaction component variants side-by-side for comparison.
 * Useful for selecting the best UI pattern for each interaction type.
 */

import { useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Check } from "lucide-react";
import type { InteractionRequest, InteractionResponseData } from "@/lib/types";
import {
  selectListVariants,
  textInputVariants,
  confirmVariants,
  type ComponentVariant,
} from "@/components/workflow/interactions";

// Sample data for demonstrations
const sampleSelectRequest: InteractionRequest = {
  interaction_id: "demo-select",
  interaction_type: "select_from_list",
  title: "Select Your Preferences",
  prompt: "Choose the options that best match your needs.",
  options: [
    { id: "opt1", label: "Modern & Minimal", description: "Clean lines, simple aesthetics, focus on whitespace" },
    { id: "opt2", label: "Bold & Vibrant", description: "Strong colors, dynamic elements, high energy" },
    { id: "opt3", label: "Classic & Elegant", description: "Timeless design, sophisticated typography" },
    { id: "opt4", label: "Playful & Creative", description: "Fun illustrations, unique layouts, personality" },
    { id: "opt5", label: "Professional & Corporate", description: "Business-focused, trustworthy, structured" },
  ],
  min_selections: 1,
  max_selections: 3,
};

const sampleTextRequest: InteractionRequest = {
  interaction_id: "demo-text",
  interaction_type: "text_input",
  title: "Project Description",
  prompt: "Describe your project in a few sentences.",
  placeholder: "Enter your description here...",
  description: "This will be used to guide the content generation process.",
  multiline: true,
};

const sampleConfirmRequest: InteractionRequest = {
  interaction_id: "demo-confirm",
  interaction_type: "confirm",
  title: "Ready to Continue?",
  prompt: "The system will generate content based on your selections.",
  description: "This process may take a few minutes.",
  yes_label: "Yes, Continue",
  no_label: "No, Go Back",
};

interface ShowcaseSectionProps {
  title: string;
  description: string;
  variants: ComponentVariant[];
  sampleRequest: InteractionRequest;
}

function ShowcaseSection({ title, description, variants, sampleRequest }: ShowcaseSectionProps) {
  const [selectedVariant, setSelectedVariant] = useState(variants[0]?.id || "");
  const [lastResponse, setLastResponse] = useState<InteractionResponseData | null>(null);

  const handleSubmit = (response: InteractionResponseData) => {
    setLastResponse(response);
    console.log("Response submitted:", response);
  };

  const currentVariant = variants.find((v) => v.id === selectedVariant);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">{title}</h2>
        <p className="text-muted-foreground">{description}</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Variant selector */}
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle className="text-lg">Variants</CardTitle>
            <CardDescription>Select a variant to preview</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {variants.map((variant) => (
              <button
                key={variant.id}
                onClick={() => {
                  setSelectedVariant(variant.id);
                  setLastResponse(null);
                }}
                className={`w-full text-left p-3 rounded-lg border transition-colors ${
                  selectedVariant === variant.id
                    ? "border-primary bg-primary/5"
                    : "border-transparent hover:bg-muted"
                }`}
              >
                <div className="flex items-center gap-2">
                  <span className="font-medium">{variant.name}</span>
                  {selectedVariant === variant.id && (
                    <Badge variant="secondary" className="ml-auto">
                      Active
                    </Badge>
                  )}
                </div>
                <p className="text-sm text-muted-foreground mt-1">
                  {variant.description}
                </p>
              </button>
            ))}
          </CardContent>
        </Card>

        {/* Preview area */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-lg">Preview: {currentVariant?.name}</CardTitle>
            <CardDescription>
              Interactive preview - try it out!
            </CardDescription>
          </CardHeader>
          <CardContent>
            {currentVariant && (
              <currentVariant.component
                request={sampleRequest}
                onSubmit={handleSubmit}
                onCancel={() => setLastResponse({ cancelled: true } as InteractionResponseData)}
              />
            )}

            {lastResponse && (
              <Alert className="mt-4">
                <Check className="h-4 w-4" />
                <AlertDescription>
                  <span className="font-medium">Response captured:</span>
                  <pre className="mt-2 text-xs overflow-auto max-h-32">
                    {JSON.stringify(lastResponse, null, 2)}
                  </pre>
                </AlertDescription>
              </Alert>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export function ComponentShowcase() {
  return (
    <div className="container mx-auto py-8 space-y-12">
      <div className="text-center space-y-2">
        <h1 className="text-4xl font-bold">Component Showcase</h1>
        <p className="text-xl text-muted-foreground">
          Compare different UI variants for each interaction type
        </p>
      </div>

      <Tabs defaultValue="select" className="space-y-8">
        <TabsList className="grid w-full max-w-md mx-auto grid-cols-3">
          <TabsTrigger value="select">Multi-Select</TabsTrigger>
          <TabsTrigger value="text">Text Input</TabsTrigger>
          <TabsTrigger value="confirm">Confirm</TabsTrigger>
        </TabsList>

        <TabsContent value="select">
          <ShowcaseSection
            title="Multi-Select Components"
            description="Different ways to select one or more options from a list."
            variants={selectListVariants}
            sampleRequest={sampleSelectRequest}
          />
        </TabsContent>

        <TabsContent value="text">
          <ShowcaseSection
            title="Text Input Components"
            description="Different ways to collect text input from users."
            variants={textInputVariants}
            sampleRequest={sampleTextRequest}
          />
        </TabsContent>

        <TabsContent value="confirm">
          <ShowcaseSection
            title="Confirmation Components"
            description="Different ways to present yes/no decisions."
            variants={confirmVariants}
            sampleRequest={sampleConfirmRequest}
          />
        </TabsContent>
      </Tabs>

      <Separator />

      {/* All variants grid */}
      <div className="space-y-6">
        <div className="text-center">
          <h2 className="text-2xl font-bold">All Variants at a Glance</h2>
          <p className="text-muted-foreground">Quick comparison of all available components</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
          {/* Select variants */}
          {selectListVariants.map((variant) => (
            <Card key={`select-${variant.id}`}>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2">
                  <Badge>Select</Badge>
                  <CardTitle className="text-base">{variant.name}</CardTitle>
                </div>
                <CardDescription className="text-xs">
                  {variant.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-0">
                <div className="border rounded-lg p-4 bg-muted/20 min-h-[200px] overflow-hidden">
                  <variant.component
                    request={{
                      ...sampleSelectRequest,
                      options: sampleSelectRequest.options?.slice(0, 3),
                    }}
                    onSubmit={() => {}}
                  />
                </div>
              </CardContent>
            </Card>
          ))}

          {/* Text variants */}
          {textInputVariants.map((variant) => (
            <Card key={`text-${variant.id}`}>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2">
                  <Badge variant="secondary">Text</Badge>
                  <CardTitle className="text-base">{variant.name}</CardTitle>
                </div>
                <CardDescription className="text-xs">
                  {variant.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-0">
                <div className="border rounded-lg p-4 bg-muted/20 min-h-[200px] overflow-hidden">
                  <variant.component
                    request={sampleTextRequest}
                    onSubmit={() => {}}
                  />
                </div>
              </CardContent>
            </Card>
          ))}

          {/* Confirm variants */}
          {confirmVariants.map((variant) => (
            <Card key={`confirm-${variant.id}`}>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Confirm</Badge>
                  <CardTitle className="text-base">{variant.name}</CardTitle>
                </div>
                <CardDescription className="text-xs">
                  {variant.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-0">
                <div className="border rounded-lg p-4 bg-muted/20 min-h-[200px] overflow-hidden">
                  <variant.component
                    request={sampleConfirmRequest}
                    onSubmit={() => {}}
                  />
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
