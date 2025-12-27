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
  structuredSelectControlledVariants,
  reviewGroupedControlledVariants,
  fileInputControlledVariants,
  type ComponentVariant,
  type ControlledVariant,
} from "@/components/workflow/interactions";
import type {
  StructuredSelectState,
  ReviewGroupedState,
  FileInputState,
} from "@/lib/interaction-state";
import {
  createStructuredSelectState,
  createReviewGroupedState,
  createFileInputState,
} from "@/lib/interaction-state";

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

const sampleStructuredSelectRequest: InteractionRequest = {
  interaction_id: "demo-structured",
  interaction_type: "select_from_structured",
  title: "Select Aesthetics",
  prompt: "Choose from the generated aesthetic options.",
  display_data: {
    multi_select: true,
    schema: {
      type: "object",
      properties: {
        aesthetics: {
          type: "array",
          items: {
            type: "object",
            properties: {
              name: { type: "string", title: "Aesthetic Name" },
              description: { type: "string", title: "Description" },
              mood: { type: "string", title: "Mood" },
            },
          },
        },
      },
    },
    data: {
      aesthetics: [
        { name: "Cyberpunk Neon", description: "Glowing neon lights against dark urban backdrops", mood: "Futuristic, edgy" },
        { name: "Soft Pastoral", description: "Gentle rolling hills and warm sunset colors", mood: "Peaceful, nostalgic" },
        { name: "Industrial Grit", description: "Raw textures, exposed materials, urban decay", mood: "Raw, authentic" },
        { name: "Ethereal Dream", description: "Soft focus, pastel colors, floating elements", mood: "Dreamy, surreal" },
      ],
    },
  },
  min_selections: 1,
  max_selections: 2,
};

const sampleReviewGroupedRequest: InteractionRequest = {
  interaction_id: "demo-review",
  interaction_type: "review_grouped",
  title: "Review Generated Prompts",
  prompt: "Review the prompts below. Add feedback to regenerate specific ones.",
  display_data: {
    schema: {
      type: "object",
      properties: {
        prompts: {
          type: "array",
          items: {
            type: "object",
            properties: {
              scene: { type: "string", title: "Scene" },
              prompt: { type: "string", title: "Image Prompt" },
              style: { type: "string", title: "Style Notes" },
            },
          },
        },
      },
    },
    data: {
      prompts: [
        { scene: "Opening", prompt: "A vast desert landscape at golden hour, lone figure walking toward distant mountains", style: "Cinematic, wide angle" },
        { scene: "Discovery", prompt: "Ancient temple entrance covered in vines, mysterious light emanating from within", style: "Atmospheric, moody" },
        { scene: "Climax", prompt: "Storm clouds gathering over a crystal spire, lightning illuminating the scene", style: "Dramatic, high contrast" },
      ],
    },
    retryable: {
      options: [
        { mode: "retry_all", label: "Regenerate All" },
        { mode: "retry_selected", label: "Regenerate Selected" },
      ],
    },
  },
};

const sampleFileInputRequest: InteractionRequest = {
  interaction_id: "demo-file",
  interaction_type: "file_input",
  title: "Upload Reference Image",
  prompt: "Upload an image to use as a style reference.",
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

// Controlled variant showcase section (for new interaction types with state)
interface ControlledShowcaseSectionProps<TState> {
  title: string;
  description: string;
  variants: ControlledVariant<TState>[];
  sampleRequest: InteractionRequest;
  createState: () => TState;
}

function ControlledShowcaseSection<TState>({
  title,
  description,
  variants,
  sampleRequest,
  createState,
}: ControlledShowcaseSectionProps<TState>) {
  const [selectedVariant, setSelectedVariant] = useState(variants[0]?.id || "");
  const [lastResponse, setLastResponse] = useState<InteractionResponseData | null>(null);
  const [state, setState] = useState<TState>(createState);

  const handleSubmit = () => {
    setLastResponse({ submitted: true, state } as unknown as InteractionResponseData);
    console.log("Response submitted:", state);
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
                  setState(createState());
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
                state={state}
                onStateChange={setState}
                onSubmit={handleSubmit}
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
        <TabsList className="grid w-full max-w-3xl mx-auto grid-cols-6">
          <TabsTrigger value="select">Select</TabsTrigger>
          <TabsTrigger value="text">Text</TabsTrigger>
          <TabsTrigger value="confirm">Confirm</TabsTrigger>
          <TabsTrigger value="structured">Structured</TabsTrigger>
          <TabsTrigger value="review">Review</TabsTrigger>
          <TabsTrigger value="file">File</TabsTrigger>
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

        <TabsContent value="structured">
          <ControlledShowcaseSection<StructuredSelectState>
            title="Structured Select Components"
            description="Select from hierarchical/grouped data structures."
            variants={structuredSelectControlledVariants}
            sampleRequest={sampleStructuredSelectRequest}
            createState={createStructuredSelectState}
          />
        </TabsContent>

        <TabsContent value="review">
          <ControlledShowcaseSection<ReviewGroupedState>
            title="Review Grouped Components"
            description="Review grouped content with optional feedback for regeneration."
            variants={reviewGroupedControlledVariants}
            sampleRequest={sampleReviewGroupedRequest}
            createState={createReviewGroupedState}
          />
        </TabsContent>

        <TabsContent value="file">
          <ControlledShowcaseSection<FileInputState>
            title="File Input Components"
            description="Upload files or enter URLs with preview."
            variants={fileInputControlledVariants}
            sampleRequest={sampleFileInputRequest}
            createState={createFileInputState}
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

          {/* Structured Select variants */}
          {structuredSelectControlledVariants.map((variant) => (
            <Card key={`structured-${variant.id}`}>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2">
                  <Badge variant="default" className="bg-purple-500">Structured</Badge>
                  <CardTitle className="text-base">{variant.name}</CardTitle>
                </div>
                <CardDescription className="text-xs">
                  {variant.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-0">
                <div className="border rounded-lg p-4 bg-muted/20 min-h-[200px] flex items-center justify-center">
                  <p className="text-sm text-muted-foreground text-center">
                    Interactive preview available in the Structured tab above
                  </p>
                </div>
              </CardContent>
            </Card>
          ))}

          {/* Review Grouped variants */}
          {reviewGroupedControlledVariants.map((variant) => (
            <Card key={`review-${variant.id}`}>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2">
                  <Badge variant="default" className="bg-amber-500">Review</Badge>
                  <CardTitle className="text-base">{variant.name}</CardTitle>
                </div>
                <CardDescription className="text-xs">
                  {variant.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-0">
                <div className="border rounded-lg p-4 bg-muted/20 min-h-[200px] flex items-center justify-center">
                  <p className="text-sm text-muted-foreground text-center">
                    Interactive preview available in the Review tab above
                  </p>
                </div>
              </CardContent>
            </Card>
          ))}

          {/* File Input variants */}
          {fileInputControlledVariants.map((variant) => (
            <Card key={`file-${variant.id}`}>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2">
                  <Badge variant="default" className="bg-emerald-500">File</Badge>
                  <CardTitle className="text-base">{variant.name}</CardTitle>
                </div>
                <CardDescription className="text-xs">
                  {variant.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-0">
                <div className="border rounded-lg p-4 bg-muted/20 min-h-[200px] flex items-center justify-center">
                  <p className="text-sm text-muted-foreground text-center">
                    Interactive preview available in the File tab above
                  </p>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
