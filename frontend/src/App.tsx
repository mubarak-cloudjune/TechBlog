import BlogCard from "./components/BlogCard";

function App() {
  return (
    <div>
      <h1>TechBlog</h1>

      <BlogCard
        title="Learning React"
        description="Understanding React components."
      />

      <BlogCard
        title="Learning TypeScript"
        description="Understanding types and interfaces."
      />

      <BlogCard
        title="Learning FastAPI"
        description="Building APIs using Python."
      />
    </div>
  );
}

export default App;