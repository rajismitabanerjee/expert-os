"use client";
import React, { useState } from 'react';

export default function ToneSlider({
  jobId = "123e4567-e89b-12d3-a456-426614174000",
}: {
  jobId?: string;
}) {
  const [toneValue, setToneValue] = useState(1); 
  const [isLoading, setIsLoading] = useState(false);
  
  const toneLabels = ["Polite", "Professional", "Firm", "Aggressive"];

  const handleToneChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const newValue = parseInt(e.target.value);
    setToneValue(newValue);
    setIsLoading(true);
    
    // Member 1 will pass the real jobId as a prop once the workspace page exists.
    try {
      const response = await fetch(`http://localhost:8000/api/v1/analysis/${jobId}/drafts`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'x-dev-user': 'member2-tester', // Bypasses Clerk Auth for local testing
        },
        body: JSON.stringify({
          content: "Current draft text",
          tone: toneLabels[newValue],
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      console.log(`✅ Backend saved draft with tone: ${toneLabels[newValue]}`);
    } catch (error) {
      console.error("❌ Failed to save draft to backend:", error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="p-4 bg-white rounded-lg shadow-sm border border-gray-200 mt-4 relative">
      {isLoading && (
        <div className="absolute top-2 right-2 text-xs text-blue-500 animate-pulse font-semibold">
          Saving...
        </div>
      )}
      
      <label className="block text-sm font-semibold text-gray-700 mb-2">
        Draft Tone: <span className="text-blue-600">{toneLabels[toneValue]}</span>
      </label>
      
      <input 
        type="range" 
        min="0" 
        max="3" 
        step="1"
        value={toneValue} 
        onChange={handleToneChange}
        className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-blue-600"
      />
      
      <div className="flex justify-between text-xs text-gray-400 mt-1">
        <span>Polite</span>
        <span>Aggressive</span>
      </div>
    </div>
  );
}