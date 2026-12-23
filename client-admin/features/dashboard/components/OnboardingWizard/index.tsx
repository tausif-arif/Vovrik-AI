"use client";

import { EditBusinessModal } from "./EditBusinessModal";
import { OfferingModal } from "./OfferingModal";
import { StepCrawlingView } from "./components/StepCrawlingView";
import { StepDeployView } from "./components/StepDeployView";
import { StepReviewView } from "./components/StepReviewView";
import { StepSourceView } from "./components/StepSourceView";
import { WizardHeader } from "./components/WizardHeader";
import { useOnboardingWizard } from "./hooks/useOnboardingWizard";

export default function OnboardingWizard() {
  const w = useOnboardingWizard();
  const hasExistingKnowledge = Boolean(w.previousSummary && w.previousSummary.docsCount > 0);

  return (
    <div className="flex min-h-screen w-full flex-col bg-canvas-soft text-ink font-sans antialiased">
      <WizardHeader
        currentStep={w.currentStep}
        showDashboardExit={hasExistingKnowledge}
        onBackToDashboard={() => w.navigate("/dashboard/home")}
      />

      <main className="flex-1 w-full max-w-6xl mx-auto px-4 sm:px-6 py-6 sm:py-8">
        {w.isLoadingExisting ? (
          <div className="py-20 text-center text-xs text-mute">Loading workspace setup…</div>
        ) : null}

        {!w.isLoadingExisting && w.currentStep === 1 ? (
          <StepSourceView
            inputMethod={w.inputMethod}
            setInputMethod={w.setInputMethod}
            url={w.url}
            setUrl={w.setUrl}
            file={w.file}
            setFile={w.setFile}
            isDraggingFile={w.isDraggingFile}
            onDragOver={w.handleFileDragOver}
            onDragLeave={w.handleFileDragLeave}
            onDrop={w.handleFileDrop}
            lockedDomain={w.lockedDomain}
            hasPreviousSetup={w.hasPreviousSetup}
            onAnalyze={w.handleAnalyze}
            onBackToReview={() => w.setCurrentStep(3)}
          />
        ) : null}

        {!w.isLoadingExisting && w.currentStep === 2 ? (
          <StepCrawlingView sourceLabel={w.url || w.file?.name || "Source"} />
        ) : null}

        {!w.isLoadingExisting && w.currentStep === 3 ? (
          <StepReviewView
            businessName={w.businessName}
            businessType={w.businessType}
            businessDescription={w.businessDescription}
            greeting={w.greeting}
            brandColor={w.brandColor}
            url={w.url}
            offerings={w.offerings}
            chips={w.chips}
            newChipInput={w.newChipInput}
            setNewChipInput={w.setNewChipInput}
            crawledPages={w.crawledPages}
            potentialIssues={w.potentialIssues}
            isActivating={w.isActivating}
            chatMessages={w.chatMessages}
            isChatSending={w.isChatSending}
            onEditBusiness={() => w.setIsEditModalOpen(true)}
            onOpenOfferingModal={w.handleOpenOfferingModal}
            onDeleteOffering={w.handleDeleteOffering}
            onAddChip={w.handleAddChip}
            onRemoveChip={w.handleRemoveChip}
            onSendSimulatorMessage={w.handleSendSimulatorMessage}
            onChangeSource={() => w.setCurrentStep(1)}
            onActivate={w.handleActivate}
          />
        ) : null}

        {!w.isLoadingExisting && w.currentStep === 4 ? (
          <StepDeployView
            businessName={w.businessName}
            apiKey={w.apiKey}
            copiedSnippet={w.copiedSnippet}
            onCopySnippet={w.handleCopySnippet}
            onGoPlayground={() => w.navigate("/dashboard/playground")}
            onGoDashboard={() => w.navigate("/dashboard/home")}
          />
        ) : null}
      </main>

      {w.isEditModalOpen ? (
        <EditBusinessModal
          initialName={w.businessName}
          initialType={w.businessType}
          initialDescription={w.businessDescription}
          initialGreeting={w.greeting}
          initialColor={w.brandColor}
          onClose={() => w.setIsEditModalOpen(false)}
          onSave={(data) => {
            w.setBusinessName(data.name);
            w.setBusinessType(data.type);
            w.setBusinessDescription(data.description);
            w.setGreeting(data.greeting);
            w.setBrandColor(data.color);
            w.setIsEditModalOpen(false);
          }}
        />
      ) : null}

      {w.isOfferingModalOpen ? (
        <OfferingModal
          initialItem={w.selectedOffering}
          onClose={() => w.setIsOfferingModalOpen(false)}
          onSave={w.handleSaveOffering}
        />
      ) : null}
    </div>
  );
}
