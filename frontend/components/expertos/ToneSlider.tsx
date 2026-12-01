"use client";
import { useState } from 'react';

export default function ToneSlider() {
  const [toneValue, setToneValue] = useState(1);
  const toneLabels = ["Polite", "Professional", "Firm", "Aggressive"];

  return (
    <div className="p-4 bg-white rounded-lg shadow-sm border border-gray-200 mt-4 relative">
      <label className="block text-sm font-semibold text-gray-700 mb-2">
        Draft Tone: <span className="text-blue-600">{toneLabels[toneValue]}</span>
      </label>
      
      <input 
        type="range" 
        min="0" 
        max="3" 
        step="1"
        value={toneValue} 
        aria-label="Draft tone"
        aria-valuetext={toneLabels[toneValue]}
        onChange={(event) => setToneValue(Number(event.target.value))}
        className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-blue-600"
      />
      
      <div className="flex justify-between text-xs text-gray-400 mt-1">
        <span>Polite</span>
        <span>Aggressive</span>
      </div>
    </div>
  );
}