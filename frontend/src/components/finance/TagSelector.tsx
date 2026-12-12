import React from "react";
import { Tag } from "lucide-react";

interface Props {
  availableTags: string[];
  selectedTags: string[];
  onChange: (tags: string[]) => void;
  disabled?: boolean;
}

export const TagSelector: React.FC<Props> = ({
  availableTags,
  selectedTags,
  onChange,
  disabled = false,
}) => {
  if (!availableTags || availableTags.length === 0) return null;

  const handleToggle = (tag: string) => {
    if (disabled) return;
    if (selectedTags.includes(tag)) {
      onChange(selectedTags.filter((t) => t !== tag));
    } else {
      onChange([...selectedTags, tag]);
    }
  };

  return (
    <div className="space-y-1.5">
      <div className="flex items-center gap-1 text-[10px] text-slate-400 font-medium">
        <Tag className="w-3 h-3" />
        <span>標籤 (Tags)</span>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {availableTags.map((tag) => {
          const isSelected = selectedTags.includes(tag);
          return (
            <button
              key={tag}
              type="button"
              disabled={disabled}
              onClick={() => handleToggle(tag)}
              className={`px-2 py-0.5 rounded-lg text-[10px] font-medium transition-all ${
                isSelected
                  ? "bg-indigo-600 text-white shadow-xs font-semibold"
                  : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-slate-700"
              }`}
            >
              #{tag}
            </button>
          );
        })}
      </div>
    </div>
  );
};
