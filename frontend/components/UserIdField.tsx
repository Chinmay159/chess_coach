"use client";

import { useEffect, useState } from "react";

import { getUserId, setUserId } from "@/lib/userId";

interface UserIdFieldProps {
  disabled?: boolean;
  onUserIdChange?: () => void;
}

export default function UserIdField({ disabled, onUserIdChange }: UserIdFieldProps) {
  const [value, setValue] = useState("demo-user");

  useEffect(() => {
    setValue(getUserId());
  }, []);

  function handleBlur() {
    setUserId(value);
    onUserIdChange?.();
  }

  return (
    <div className="rounded-xl border border-slate-700/60 bg-slate-900/40 p-4">
      <label htmlFor="user-id" className="block text-sm font-medium text-slate-200">
        Player ID
      </label>
      <p className="mt-1 text-xs text-slate-500">
        Games analyzed with this ID are saved for your profile. Use the same ID on
        the profile page.
      </p>
      <input
        id="user-id"
        type="text"
        value={value}
        disabled={disabled}
        onChange={(event) => setValue(event.target.value)}
        onBlur={handleBlur}
        className="mt-3 w-full rounded-lg border border-slate-600 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500 disabled:opacity-50"
        placeholder="demo-user"
      />
    </div>
  );
}
