import mermaid from "mermaid";
import { useEffect, useRef, useState } from "react";

mermaid.initialize({
  startOnLoad: false,
  theme: "dark",
  securityLevel: "loose",
  fontFamily: "inherit",
});

let idCounter = 0;

export function MermaidDiagram({ chart }: { chart: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [svg, setSvg] = useState<string>("");
  const [error, setError] = useState<boolean>(false);
  const [mousePos, setMousePos] = useState({ x: 50, y: 50 });
  const [isHovering, setIsHovering] = useState(false);
  const id = useRef(`mermaid-${Date.now()}-${idCounter++}`);

  useEffect(() => {
    let isMounted = true;
    
    async function renderChart() {
      if (!chart.trim()) return;
      
      try {
        const { svg: renderedSvg } = await mermaid.render(id.current, chart);
        if (isMounted) {
          setSvg(renderedSvg);
          setError(false);
        }
      } catch (err) {
        console.error("Mermaid parsing failed", err);
        if (isMounted) {
          setError(true);
        }
      }
    }

    renderChart();
    
    return () => {
      isMounted = false;
    };
  }, [chart]);

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!containerRef.current) return;
    const { left, top, width, height } = containerRef.current.getBoundingClientRect();
    const x = ((e.clientX - left) / width) * 100;
    const y = ((e.clientY - top) / height) * 100;
    setMousePos({ x, y });
  };

  if (error) {
    return (
      <div className="my-4 rounded-xl border border-destructive/20 bg-destructive/10 p-4 shadow-sm">
        <p className="text-sm font-semibold text-destructive-foreground mb-2">
          Failed to render architecture diagram.
        </p>
        <pre className="text-xs text-destructive-foreground/80 overflow-x-auto whitespace-pre-wrap">
          {chart}
        </pre>
      </div>
    );
  }

  if (!svg) {
    return (
      <div className="my-4 flex h-32 items-center justify-center rounded-xl border border-border bg-card shadow-sm animate-pulse">
        <span className="text-sm text-muted-foreground">Drawing diagram...</span>
      </div>
    );
  }

  return (
    <div 
      className="relative my-4 flex justify-center rounded-xl border border-border bg-card shadow-sm overflow-hidden h-[500px]"
      ref={containerRef}
      onMouseMove={handleMouseMove}
      onMouseEnter={() => setIsHovering(true)}
      onMouseLeave={() => setIsHovering(false)}
    >
      <div className="absolute inset-0 z-10 pointer-events-none">
        {isHovering && (
          <div className="absolute top-4 right-4 bg-background/80 text-foreground text-xs px-2 py-1 rounded-md backdrop-blur-sm border border-border">
            Zooming
          </div>
        )}
      </div>
      <div
        className="w-full h-full flex items-center justify-center p-6 transition-transform duration-200 ease-out"
        style={{
          transform: isHovering ? "scale(2.5)" : "scale(1)",
          transformOrigin: `${mousePos.x}% ${mousePos.y}%`,
          cursor: isHovering ? "zoom-in" : "default"
        }}
        dangerouslySetInnerHTML={{ __html: svg }}
      />
    </div>
  );
}
