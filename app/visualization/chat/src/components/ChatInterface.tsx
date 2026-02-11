
import React, { useState, useRef, useEffect } from 'react';
import { Send, User, Bot, Loader2 } from 'lucide-react';
import { sendMessage, AgentResponse } from '../services/agent';
import { A2UIRenderer } from './A2UIRenderer';

interface Message {
    role: 'user' | 'agent';
    content: any; // String or A2UI JSON
    timestamp: number;
}

export function ChatInterface() {
    const [messages, setMessages] = useState<Message[]>([
        {
            role: 'agent',
            content: "Hello! I'm your Process Agent. You can ask me to visualize processes or analyze data.",
            timestamp: Date.now(),
        },
    ]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const scrollRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        if (scrollRef.current) {
            scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
    }, [messages]);

    const handleSend = async () => {
        if (!input.trim()) return;

        const userMsg: Message = { role: 'user', content: input, timestamp: Date.now() };
        setMessages((prev) => [...prev, userMsg]);
        setInput('');
        setIsLoading(true);

        try {
            const response = await sendMessage(input);
            const newMessages: Message[] = [];

            // 1. Text Response
            if (response.text) {
                let content = response.text;
                // Try to parse if it looks like JSON and has type: process-map
                if (typeof content === 'string' && (content.trim().startsWith('{') || content.includes('```json'))) {
                    try {
                        let jsonStr = content;
                        // Strip markdown code blocks if present
                        if (jsonStr.includes('```json')) {
                            jsonStr = jsonStr.replace(/```json/g, '').replace(/```/g, '');
                        } else if (jsonStr.includes('```')) {
                            jsonStr = jsonStr.replace(/```/g, '');
                        }

                        const parsed = JSON.parse(jsonStr);
                        if (parsed.type === 'process-map' || parsed.type === 'mermaid') {
                            content = parsed;
                        }
                    } catch (e) {
                        // Ignore parse error, treat as text
                        console.log("Failed to parse potential JSON in text response", e);
                    }
                }
                newMessages.push({ role: 'agent', content: content, timestamp: Date.now() });
            }

            // 2. Tool Calls (A2UI) based on tool name
            // We look for 'render_process_view' or similar
            if (response.toolCalls) {
                response.toolCalls.forEach((tool) => {
                    if (tool.name === 'render_process_view' || tool.name === 'visualization_render_process_view') {
                        // The tool args ARE the A2UI payload (or close to it)
                        // Ideally the tool returns the payload, but here we might just have the call args 
                        // implying the agent WANTS to render. 
                        // ACTUALLY: The implementation plan says the tool RETURNS the payload.
                        // But in ADK, the tool OUTPUT is what we usually render.
                        // If the agent calls the tool, we (the client) need to know the result.
                        // If the ADK executes it, it returns the result in the tool_outputs or just part of the stream.
                        // Let's assume the response structure includes 'tool_outputs' or we treat the ARGUMENTS as the intent to render
                        // if it's a "client-side tool".

                        // Client-side tool pattern: The agent sends a tool call, we (client) execute it (render it).
                        // So we use tool.args as the props for the UI.

                        // FIX: backend tool uses 'process_data', frontend expects 'data' prop
                        // We map process_data to data if needed
                        const props = { ...tool.args };
                        if (props.process_data && !props.data) {
                            props.data = props.process_data;
                        }

                        newMessages.push({
                            role: 'agent',
                            content: {
                                type: 'process-map',
                                props: props
                            },
                            timestamp: Date.now() + 1
                        });
                    }
                });
            }

            // 3. Tool Outputs (Direct A2UI from skip_summarization)
            if (response.toolOutputs) {
                response.toolOutputs.forEach((output) => {
                    // Check if output is from our visualization tool
                    // The name might be the function name
                    if (output.name && (output.name.includes('render_process_view') || output.name.includes('to_process_overview'))) {
                        try {
                            let content = output.response;

                            // Adjust based on actual ADK response structure which might wrap result
                            if (content && typeof content === 'object' && content.result) {
                                content = content.result;
                            }

                            if (typeof content === 'string') {
                                try {
                                    content = JSON.parse(content);
                                } catch (e) {
                                    // if parse fails, maybe it's not JSON, ignore
                                }
                            }

                            if (content && content.type === 'process-map') {
                                newMessages.push({
                                    role: 'agent',
                                    content: content,
                                    timestamp: Date.now() + 2
                                });
                            }
                        } catch (e) {
                            console.error("Failed to parse tool output for A2UI", e);
                        }
                    }
                });
            }

            setMessages((prev) => [...prev, ...newMessages]);
        } catch (error) {
            console.error(error);
            setMessages((prev) => [
                ...prev,
                { role: 'agent', content: "Sorry, something went wrong.", timestamp: Date.now() },
            ]);
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="flex flex-col h-full bg-slate-50">
            {/* Header */}
            <div className="p-4 border-b bg-white shadow-sm flex items-center gap-2">
                <div className="p-2 bg-blue-100 rounded-lg text-blue-600">
                    <Bot size={20} />
                </div>
                <div>
                    <h1 className="font-bold text-slate-800">Process Assistant</h1>
                    <p className="text-xs text-slate-500">Powered by Gemini & A2UI</p>
                </div>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-6" ref={scrollRef}>
                {messages.map((msg, i) => (
                    <div
                        key={i}
                        className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}
                    >
                        <div
                            className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${msg.role === 'user' ? 'bg-blue-600 text-white' : 'bg-slate-200 text-slate-600'
                                }`}
                        >
                            {msg.role === 'user' ? <User size={16} /> : <Bot size={16} />}
                        </div>

                        <div
                            className={`max-w-[80%] rounded-2xl p-4 shadow-sm ${msg.role === 'user'
                                ? 'bg-blue-600 text-white rounded-br-none'
                                : 'bg-white border border-slate-100 text-slate-800 rounded-bl-none'
                                }`}
                        >
                            <A2UIRenderer
                                content={msg.content}
                                className={msg.role === 'user' ? 'text-white prose-invert' : ''}
                            />
                        </div>
                    </div>
                ))}

                {isLoading && (
                    <div className="flex items-center gap-2 text-slate-400 text-sm ml-12">
                        <Loader2 size={14} className="animate-spin" />
                        Thinking...
                    </div>
                )}
            </div>

            {/* Input */}
            <div className="p-4 bg-white border-t">
                <div className="flex gap-2 max-w-4xl mx-auto">
                    <input
                        type="text"
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                        placeholder="Describe the process you want to see..."
                        disabled={isLoading}
                        className="flex-1 px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all disabled:opacity-50"
                    />
                    <button
                        onClick={handleSend}
                        disabled={!input.trim() || isLoading}
                        className="p-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 disabled:opacity-50 disabled:hover:bg-blue-600 transition-colors shadow-lg shadow-blue-200"
                    >
                        <Send size={20} />
                    </button>
                </div>
            </div>
        </div>
    );
}
