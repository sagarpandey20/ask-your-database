import { useQuestions } from "../hooks/useQuestions.js";
import { useSavedQueries } from "../hooks/useSavedQueries.js";
import DatabasePanel from "./DatabasePanel.jsx";
import ErrorMessage from "./ErrorMessage.jsx";
import HistoryList from "./HistoryList.jsx";
import LoadingMessage from "./LoadingMessage.jsx";
import QuestionForm from "./QuestionForm.jsx";
import ResultPanel from "./ResultPanel.jsx";
import SavedList from "./SavedList.jsx";
import SuggestedQuestions from "./SuggestedQuestions.jsx";

export default function Workspace() {
  const questions = useQuestions();
  const { saved, isSaved, toggle } = useSavedQueries();
  const { history, selected, pendingQuestion, error } = questions;
  const isLoading = pendingQuestion !== null;
  const isEmpty = !selected && !isLoading && !error;

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[1fr_19rem]">
      <div className="min-w-0 px-5 pb-16 sm:px-10">
        <header className="py-6">
          <a href="#" className="text-lg font-bold hover:text-teal">
            Ask Your Database
          </a>
        </header>

        <main className="mx-auto max-w-4xl pt-4 sm:pt-8">
          <QuestionForm onAsk={questions.ask} isLoading={isLoading} />

          {/* aria-live tells screen readers when the answer arrives. */}
          <div aria-live="polite" className="mt-10">
            {isEmpty && <SuggestedQuestions onAsk={questions.ask} />}
            {isLoading && (
              <LoadingMessage question={pendingQuestion} onCancel={questions.cancel} />
            )}
            {error && (
              <ErrorMessage
                question={error.question}
                message={error.message}
                onRetry={error.retry}
              />
            )}
            {selected && !isLoading && (
              <ResultPanel
                key={selected.id}
                entry={selected}
                isSaved={isSaved(selected.response.sql)}
                onToggleSaved={() => toggle(selected.response)}
                onAskAgain={() => questions.ask(selected.response.question, selected.previous)}
                onFollowUp={questions.ask}
                onRunSql={questions.runEdited}
              />
            )}
          </div>
        </main>
      </div>

      <aside className="space-y-10 bg-mist px-5 py-8 sm:px-10 lg:sticky lg:top-0 lg:h-screen lg:overflow-y-auto lg:px-6">
        <SavedList saved={saved} onRun={questions.runSaved} onRemove={toggle} />
        <HistoryList
          history={history}
          selectedId={selected?.id}
          onSelect={questions.select}
          onClear={questions.clearHistory}
        />
        <DatabasePanel />
      </aside>
    </div>
  );
}
