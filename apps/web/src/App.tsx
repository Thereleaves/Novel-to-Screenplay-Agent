import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import ClassroomArchive from '@/pages/ClassroomArchive'
import FullTextPage from '@/pages/FullTextPage'
import MainLayout from '@/layouts/MainLayout'
import ProjectList from '@/pages/ProjectList'
import ImportPage from '@/pages/ImportPage'
import StructureConfirm from '@/pages/StructureConfirm'
import ScreenplayPage from '@/pages/ScreenplayPage'
import RolebookPage from '@/pages/RolebookPage'
import ComparePage from '@/pages/ComparePage'
import ChapterExperiment from '@/pages/ChapterExperiment'
import ReplayCandidate from '@/pages/ReplayCandidate'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {import.meta.env.VITE_CHAPTER_EXPERIMENT === 'true' &&
          <Route path="/chapter-experiment" element={<ChapterExperiment />} />}
        {import.meta.env.VITE_CHAPTER_EXPERIMENT === 'true' &&
          <Route path="/chapter-replay" element={<ReplayCandidate />} />}
        {import.meta.env.VITE_CHAPTER_EXPERIMENT === 'true' &&
          <Route path="/chapter-generation" element={<ReplayCandidate key="generation" kind="generation" />} />}
        <Route path="/" element={<Navigate to="/projects" replace />} />
        <Route element={<MainLayout />}><Route path="/archive" element={<ClassroomArchive/>}/></Route>
        <Route path="/projects" element={<MainLayout />}>
          <Route index element={<ProjectList />} />
        </Route>
        <Route path="/projects/:projectId" element={<MainLayout />}>
          <Route path="import" element={<ImportPage />} />
          <Route path="fulltext/:stage" element={<FullTextPage />} />
          <Route path="structure" element={<StructureConfirm />} />
          <Route path="screenplay" element={<ScreenplayPage />} />
          <Route path="rolebook" element={<RolebookPage />} />
          <Route path="compare" element={<ComparePage />} />
        </Route>
        <Route path="*" element={<Navigate to="/projects" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
