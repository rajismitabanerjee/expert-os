"use client";
import { useState } from 'react';
import ToneSlider from '../../components/expertos/ToneSlider';
import ELI5Tooltip from '../../components/expertos/ELI5Tooltip';
import AlertBanner from '../../components/expertos/AlertBanner';
import { triggerEscalation } from '../../lib/api';

export default function TestPage() {
  const [showAlert, setShowAlert] = useState(false);
  const mockJobId = "123e4567-e89b-12d3-a456-426614174000";

  const handleEscalate = async () => {
    try {
      await triggerEscalation(mockJobId, "High value claim", setShowAlert);
    } catch (error) {
      console.error("Escalation failed:", error);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 p-10">
      <AlertBanner show={showAlert} onClose={() => setShowAlert(false)} />
      
      <h1 className="text-3xl font-bold mb-6">Member 2 Component Testing</h1>
      
      <div className="mb-6 flex gap-4">
        <button 
          onClick={() => setShowAlert(true)}
          className="bg-blue-600 text-white px-4 py-2 rounded font-bold hover:bg-blue-700"
        >
          Simulate High-Risk Claim Alert
        </button>
        <button 
          onClick={handleEscalate}
          className="bg-amber-600 text-white px-4 py-2 rounded font-bold hover:bg-amber-700"
        >
          Escalate via Backend
        </button>
      </div>

      <div className="max-w-md">
        <ToneSlider />
        <div className="mt-10 p-6 bg-white rounded-lg border text-gray-700">
          The patient was denied coverage for procedure <ELI5Tooltip text="CPT 99213" definition="A standard office visit for an established patient." /> because it was not medically necessary.
        </div>
      </div>
    </div>
  );
}