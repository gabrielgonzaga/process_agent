
import React, { useEffect, useRef } from 'react';
import mermaid from 'mermaid';

mermaid.initialize({
  startOnLoad: false,
  theme: 'default',
  securityLevel: 'loose',
});

interface MermaidProps {
  chart: string;
}

export const Mermaid: React.FC<MermaidProps> = ({ chart }) => {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (containerRef.current) {
      mermaid.render(`mermaid-${Math.random().toString(36).substr(2, 9)}`, chart).then(({ svg }) => {
        if (containerRef.current) {
          containerRef.current.innerHTML = svg;
        }
      }).catch(err => {
        console.error("Mermaid failed to render", err);
        if (containerRef.current) {
          containerRef.current.innerHTML = `
                <div class="text-red-500 text-xs border border-red-200 bg-red-50 p-2 rounded">
                    <p class="font-bold">Failed to render diagram</p>
                    <pre class="mt-2 overflow-x-auto whitespace-pre-wrap">${chart.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</pre>
                    <p class="mt-1 text-slate-500">${err}</p>
                </div>
              `;
        }
      });
    }
  }, [chart]);

  return <div className="mermaid-diagram overflow-x-auto p-4 bg-white rounded-lg border border-slate-200" ref={containerRef} />;
};
