import { useCallback, useEffect, useState } from 'react';

import { api } from './api';
import NewStoryForm from './components/NewStoryForm';
import StoryDetail from './components/StoryDetail';
import StoryList from './components/StoryList';
import type { Project, StorySummary } from './types';

export default function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<number | null>(null);
  const [stories, setStories] = useState<StorySummary[]>([]);
  const [selected, setSelected] = useState<number | null>(() => Number(location.hash.slice(1)) || null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.projects()
      .then((ps) => {
        setProjects(ps);
        setProjectId((cur) => cur ?? ps[0]?.id ?? null);
      })
      .catch((e) => setError(`Can't reach the API: ${e.message}`));
  }, []);

  const refreshStories = useCallback(async () => {
    if (projectId == null) return;
    setStories(await api.stories(projectId));
  }, [projectId]);

  useEffect(() => {
    refreshStories().catch((e) => setError(e.message));
  }, [refreshStories]);

  useEffect(() => {
    if (selected) history.replaceState(null, '', `#${selected}`);
  }, [selected]);

  const project = projects.find((p) => p.id === projectId);

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">storyforge</div>
        <label className="sr-only" htmlFor="project">Project</label>
        <select id="project" value={projectId ?? ''} onChange={(e) => setProjectId(Number(e.target.value))}>
          {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        <button className="primary block" onClick={() => setCreating(true)} disabled={projectId == null}>+ New story</button>
        <StoryList stories={stories} selected={selected} onSelect={(id) => { setSelected(id); setCreating(false); }} />
        {project && (
          <a className="subtle-link" href={`/api/projects/${project.id}/export/xray-csv`}>
            Export approved tests (Xray CSV)
          </a>
        )}
      </aside>

      <main className="main">
        {error && <div className="alert error" role="alert">{error}</div>}
        {creating && projectId != null ? (
          <NewStoryForm
            projectId={projectId}
            onCancel={() => setCreating(false)}
            onCreated={async (story) => {
              setCreating(false);
              await refreshStories();
              setSelected(story.id);
            }}
          />
        ) : selected ? (
          <StoryDetail
            key={selected}
            storyId={selected}
            onChanged={refreshStories}
            onDeleted={async () => {
              setSelected(null);
              history.replaceState(null, '', location.pathname);
              await refreshStories();
            }}
          />
        ) : (
          <div className="empty">
            <h1>Pick a story</h1>
            <p>Select a user story on the left, or create one, then generate test cases from its acceptance criteria.</p>
          </div>
        )}
      </main>
    </div>
  );
}
