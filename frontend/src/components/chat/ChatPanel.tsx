import { Button } from "@/components/ui/button";
import { Briefcase, Layout, Palette, RotateCcw, ShoppingBag, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ChatBubble } from "./ChatBubble";
import { ChatInput } from "./ChatInput";

interface Message {
  id: string;
  content: string;
  isUser: boolean;
  timestamp: string;
}

// API configuration
const API_BASE_URL = "http://localhost:8000/api";

// API functions
const sendChatMessage = async (content: string): Promise<string> => {
  try {
    const response = await fetch(`${API_BASE_URL}/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ content }),
    });
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    return data.response;
  } catch (error) {
    console.error("Error sending chat message:", error);
    return "Sorry, I encountered an error processing your request. Please try again.";
  }
};

const createWebApp = async (description: string, projectName: string) => {
  try {
    const response = await fetch(`${API_BASE_URL}/create-app`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ 
        description, 
        project_name: projectName 
      }),
    });
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    return await response.json();
  } catch (error) {
    console.error("Error creating web app:", error);
    throw error;
  }
};



const demoSuggestions = [
  {
    icon: Layout,
    title: "Landing Page",
    description: "Create a modern startup landing page",
  },
  {
    icon: ShoppingBag,
    title: "E-commerce",
    description: "Build an online store with products",
  },
  {
    icon: Briefcase,
    title: "Portfolio",
    description: "Design a personal portfolio site",
  },
  {
    icon: Palette,
    title: "Dashboard",
    description: "Create an analytics dashboard",
  },
];

export const ChatPanel = () => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isTyping, setIsTyping] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const maxMessages = 10; // Keep context to 10 messages

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async (content: string) => {
    const newMessage: Message = {
      id: Date.now().toString(),
      content,
      isUser: true,
      timestamp: new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      }),
    };
    
    setMessages((prev) => {
      const updated = [...prev, newMessage];
      // Keep only last 10 messages for context management
      return updated.length > maxMessages ? updated.slice(-maxMessages) : updated;
    });
    setIsTyping(true);

    try {
      // Send message to backend via HTTP
      const response = await sendChatMessage(content);
      
      const aiResponse: Message = {
        id: (Date.now() + 1).toString(),
        content: response,
        isUser: false,
        timestamp: new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
      };
      
      setMessages((prev) => {
        const updated = [...prev, aiResponse];
        return updated.length > maxMessages ? updated.slice(-maxMessages) : updated;
      });
    } catch (error) {
      const errorResponse: Message = {
        id: (Date.now() + 1).toString(),
        content: "Sorry, I encountered an error processing your request. Please check if the backend server is running and try again.",
        isUser: false,
        timestamp: new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
      };
      setMessages((prev) => {
        const updated = [...prev, errorResponse];
        return updated.length > maxMessages ? updated.slice(-maxMessages) : updated;
      });
    } finally {
      setIsTyping(false);
    }
  };

  const handleCreateApp = async (description: string, projectName: string) => {
    const newMessage: Message = {
      id: Date.now().toString(),
      content: `🚀 Creating web application: "${projectName}"\n\nDescription: ${description}`,
      isUser: true,
      timestamp: new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      }),
    };
    
    setMessages((prev) => {
      const updated = [...prev, newMessage];
      return updated.length > maxMessages ? updated.slice(-maxMessages) : updated;
    });
    setIsTyping(true);

    try {
      // Send create app request to backend via HTTP
      const result = await createWebApp(description, projectName);
      
      let resultContent: string;
      if (result.success) {
        resultContent = `✅ Web application created successfully!\n\n📁 Project Path: ${result.project_path}\n🔧 Setup: ${result.setup_result}\n💻 VS Code: ${result.vscode_result}\n\n🤖 AI Response: ${result.code_response}\n\n🚀 Your app is ready! Check your desktop for the new project folder.`;
      } else {
        resultContent = `❌ Error creating web application: ${result.error}`;
      }
      
      const resultMessage: Message = {
        id: (Date.now() + 1).toString(),
        content: resultContent,
        isUser: false,
        timestamp: new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
      };
      
      setMessages((prev) => {
        const updated = [...prev, resultMessage];
        return updated.length > maxMessages ? updated.slice(-maxMessages) : updated;
      });
    } catch (error) {
      const errorResponse: Message = {
        id: (Date.now() + 1).toString(),
        content: "❌ Failed to create web application. Please check if the backend server is running and try again.",
        isUser: false,
        timestamp: new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
      };
      setMessages((prev) => {
        const updated = [...prev, errorResponse];
        return updated.length > maxMessages ? updated.slice(-maxMessages) : updated;
      });
    } finally {
      setIsTyping(false);
    }
  };

  const handleSuggestionClick = (suggestion: typeof demoSuggestions[0]) => {
    const projectName = `${suggestion.title.toLowerCase().replace(/\s+/g, '-')}-app`;
    const description = `Create a ${suggestion.title.toLowerCase()}: ${suggestion.description}. Use modern React with TypeScript, Tailwind CSS, and Accenture UI components. Make it responsive and include proper navigation.`;
    handleCreateApp(description, projectName);
  };

  const handleClearChat = () => {
    setMessages([]);
    setIsTyping(false);
  };

  return (
    <div className="flex flex-col h-full bg-[hsl(var(--chat-panel-bg))]">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-border">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-primary">
            <Sparkles className="w-4 h-4 text-primary-foreground" />
          </div>
          <div>
            <h2 className="font-semibold text-foreground tracking-tight">Cuable</h2>
            <p className="text-xs text-muted-foreground">AI Assistant</p>
          </div>
        </div>
        {messages.length > 0 && (
          <Button
            variant="ghost"
            size="sm"
            onClick={handleClearChat}
            className="text-muted-foreground hover:text-foreground"
          >
            <RotateCcw className="w-4 h-4 mr-2" />
            Clear
          </Button>
        )}
      </div>

      {/* Messages or Empty State */}
      <div className="flex-1 overflow-y-auto px-6">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full py-8">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-primary/20 to-primary/10 flex items-center justify-center mb-6">
              <Sparkles className="w-8 h-8 text-primary" />
            </div>
            <h3 className="text-xl font-semibold text-foreground mb-3">
              Let's build something amazing
            </h3>
            <p className="text-sm text-muted-foreground mb-8 text-center max-w-sm leading-relaxed">
              Describe your idea in natural language and I'll help you create it. Choose from the suggestions below or type your own request.
            </p>
            
            <div className="grid grid-cols-2 gap-3 w-full max-w-md">
              {demoSuggestions.map((suggestion) => (
                <button
                  key={suggestion.title}
                  onClick={() => handleSuggestionClick(suggestion)}
                  className="flex flex-col items-start p-4 rounded-xl bg-card hover:bg-accent border border-border transition-all duration-200 text-left group hover:shadow-sm"
                >
                  <suggestion.icon className="w-5 h-5 text-primary mb-3 group-hover:scale-110 transition-transform" />
                  <span className="text-sm font-medium text-foreground mb-1">
                    {suggestion.title}
                  </span>
                  <span className="text-xs text-muted-foreground leading-relaxed">
                    {suggestion.description}
                  </span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="py-6 space-y-4">
            {messages.map((message) => (
              <ChatBubble
                key={message.id}
                message={message.content}
                isUser={message.isUser}
                timestamp={message.timestamp}
              />
            ))}
            {isTyping && (
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center flex-shrink-0">
                  <Sparkles className="w-4 h-4 text-primary-foreground" />
                </div>
                <div className="flex items-center gap-1 bg-secondary px-4 py-3 rounded-2xl">
                  <div className="flex gap-1">
                    <div className="w-2 h-2 bg-muted-foreground rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></div>
                    <div className="w-2 h-2 bg-muted-foreground rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></div>
                    <div className="w-2 h-2 bg-muted-foreground rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></div>
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input */}
      <div className="p-4 border-t border-border">
        <ChatInput onSend={handleSend} placeholder="Describe what you want to build..." />
      </div>
    </div>
  );
};
