import { useOwnData } from "../hooks/useOwnData.js";
import { useQuestions } from "../hooks/useQuestions.js";
import { useSavedQueries } from "../hooks/useSavedQueries.js";
import { showRupees } from "../lib/format.js";
import DatabasePanel from "./DatabasePanel.jsx";
import ErrorMessage from "./ErrorMessage.jsx";
import HistoryList from "./HistoryList.jsx";
import LoadingMessage from "./LoadingMessage.jsx";
import QuestionForm from "./QuestionForm.jsx";
import ResultPanel from "./ResultPanel.jsx";
import SavedList from "./SavedList.jsx";
import SourcePicker from "./SourcePicker.jsx";
import SuggestedQuestions from "./SuggestedQuestions.jsx";

export default function Workspace() {
  const { ownData, isLoading, error, upload, connect, remove } = useOwnData();
  showRupees(ownData?.uses_rupees ?? true);

  // A new key makes React start again with an empty page, so that answers from
  // one source can never appear beside another.
  return (
    <WorkspacePage
      key={ownData?.key ?? "sample"}
      ownData={ownData}
      sourcePicker={
        <SourcePicker
          ownData={ownData}
          isLoading={isLoading}
          error={error}
          onUpload={upload}
          onConnect={connect}
          onRemove={remove}
        />
      }
    />
  );
}

function WorkspacePage({ ownData, sourcePicker }) {
  const questions = useQuestions(ownData?.key);
  const { saved, isSaved, toggle } = useSavedQueries(ownData?.key);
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
          {sourcePicker}
          <QuestionForm
            onAsk={questions.ask}
            isLoading={isLoading}
            placeholder={ownData ? "Ask anything about your data" : undefined}
          />

          {/* aria-live tells screen readers when the answer arrives. */}
          <div aria-live="polite" className="mt-10">
            {isEmpty && <SuggestedQuestions onAsk={questions.ask} ownData={ownData} />}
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
          isStored={!ownData}
        />
        <DatabasePanel ownData={ownData} />
      </aside>
    </div>
  );
}
