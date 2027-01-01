"""Tools and technologies a posting can ask for, by their usual names: the one list code uses to find which of
them a posting asks for that your profile lacks (resume/choose.py gaps, D42), and that truth.py checks a reworded
line against. (score.OTHER_TECH is different: technology outside your stack, which lowers the fit score.)

Names are matched as written, capitals included ("react" in prose isn't React). Names that are also everyday words
("Go", "Less", "Bun", "Express", "Segment"...) are left out: "Less than two years" would read as a missing skill.
Add a name here when postings you see ask for it.
"""

KNOWN_SKILLS = [
    # languages
    "TypeScript", "JavaScript", "Python", "Java", "SQL", "HTML", "CSS",
    # frontend
    "React", "Next.js", "Redux", "Zustand", "MobX", "React Query", "TanStack", "Vite", "Webpack", "esbuild",
    "Babel", "Turborepo", "Nx", "Tailwind", "Sass", "styled-components", "CSS Modules",
    "Radix", "shadcn", "Material UI", "Chakra", "Storybook", "Chromatic", "Figma", "D3", "Three.js", "WebGL",
    "Web Components", "WebSockets", "WebRTC", "Service Workers", "PWA", "React Native", "Electron",
    # testing
    "Jest", "Vitest", "Playwright", "Cypress", "Testing Library", "Selenium", "Puppeteer",
    # backend and data
    "Node.js", "NestJS", "Fastify", "Deno", "FastAPI", "Django", "Flask", "tRPC", "REST",
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "DynamoDB", "Elasticsearch", "Prisma", "Supabase", "Firebase",
    "Snowflake", "BigQuery", "dbt", "Airflow",
    # cloud and delivery
    "AWS", "GCP", "Azure", "Vercel", "Netlify", "Cloudflare", "Docker", "Kubernetes", "GitHub Actions", "CircleCI",
    "Jenkins", "Datadog", "Sentry", "Grafana", "OpenTelemetry", "LaunchDarkly", "Amplitude", "Mixpanel",
    # AI
    "LangChain", "LangGraph", "LlamaIndex", "OpenAI", "Anthropic", "Hugging Face", "Pinecone", "Weaviate", "pgvector",
    "LangSmith", "MCP", "RAG", "vLLM", "Ollama",
]
