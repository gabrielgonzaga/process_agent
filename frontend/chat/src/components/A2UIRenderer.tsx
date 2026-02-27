
import React from 'react';
import ReactMarkdown from 'react-markdown';
import { ProcessOverviewGraph } from './ProcessOverviewGraph';
import { Mermaid } from './Mermaid';

interface A2UIComponent {
    type: string;
    props: any;
    children?: A2UIComponent[];
}

interface A2UIRendererProps {
    content: A2UIComponent | string;
    onAction?: (action: any) => void;
    className?: string;
}

export function A2UIRenderer({ content, onAction, className = '' }: A2UIRendererProps) {
    // If content is a string, render as markdown
    if (typeof content === 'string') {
        return (
            <div className={`prose prose-sm max-w-none ${className || 'text-slate-700'}`}>
                <ReactMarkdown
                    components={{
                        code(props) {
                            const { children, className, node, ...rest } = props
                            const match = /language-(\w+)/.exec(className || '')
                            if (match && match[1] === 'mermaid') {
                                return <Mermaid chart={String(children).replace(/\n$/, '')} />
                            }
                            return (
                                <code {...rest} className={className}>
                                    {children}
                                </code>
                            )
                        }
                    }}
                >
                    {content}
                </ReactMarkdown>
            </div>
        );
    }

    // Handle specific component types
    switch (content.type) {
        case 'container':
            return (
                <div className={`flex flex-col gap-4 ${content.props.className || ''}`}>
                    {content.children?.map((child, i) => (
                        <A2UIRenderer key={i} content={child} onAction={onAction} />
                    ))}
                </div>
            );

        case 'process-map':
            // This maps the 'process-map' A2UI component to our existing ProcessOverviewGraph
            return (
                <div className="h-[500px] w-full min-w-[600px] border rounded-lg overflow-hidden bg-slate-50 relative">
                    {/* We intentionally don't pass onProcessSelect because in chat, maybe we just view it? 
               Or we could wire it up to another action. */}
                    <ProcessOverviewGraph
                        onProcessSelect={(process) => console.log('Selected:', process)}
                        selectedProcessId={null}
                        data={content.props.data}
                    />
                    {content.props.title && (
                        <div className="absolute top-0 left-0 right-0 p-2 bg-white/80 border-b backdrop-blur-sm z-10 text-xs font-semibold text-center text-slate-500">
                            {content.props.title}
                        </div>
                    )}
                </div>
            );

        case 'chart':
            // Placeholder for future charts
            return (
                <div className="p-4 border rounded bg-white">
                    <p className="font-bold text-gray-500">Chart: {content.props.title}</p>
                    <pre className="text-xs bg-gray-100 p-2 mt-2">{JSON.stringify(content.props.data, null, 2)}</pre>
                </div>
            );

        case 'text':
            return <p className={content.props.className}>{content.props.content}</p>;

        default:
            // Fallback for unknown types
            return (
                <div className="text-red-500 text-xs border border-red-200 p-2 rounded bg-red-50">
                    Unknown A2UI Component: {content.type}
                </div>
            );
    }
}
