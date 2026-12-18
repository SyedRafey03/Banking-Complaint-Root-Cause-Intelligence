import React, { useEffect, useRef, useState } from 'react';
import { User as UserIcon } from 'lucide-react';
import { api } from '../api/client';
import type { AuthUser, ThemeMode } from '../types';

interface SettingsTabProps {
  user: AuthUser;
  theme: ThemeMode;
  onUserUpdated: (user: AuthUser) => void;
  onThemeChange: (mode: ThemeMode) => Promise<void> | void;
}

function resizeImageToDataUrl(file: File, maxSize = 256): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Could not read the selected image file.'));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () =>
        reject(new Error('Invalid image file. Please select a PNG, JPG, or WEBP photo.'));
      img.onload = () => {
        const scale = Math.min(1, maxSize / Math.max(img.width, img.height));
        const width = Math.max(1, Math.round(img.width * scale));
        const height = Math.max(1, Math.round(img.height * scale));
        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        if (!ctx) {
          reject(new Error('Canvas rendering unavailable.'));
          return;
        }
        ctx.drawImage(img, 0, 0, width, height);
        const outputMime = file.type === 'image/png' ? 'image/png' : 'image/jpeg';
        resolve(canvas.toDataURL(outputMime, 0.86));
      };
      img.src = String(reader.result);
    };
    reader.readAsDataURL(file);
  });
}

export const SettingsTab: React.FC<SettingsTabProps> = ({
  user,
  theme,
  onUserUpdated,
  onThemeChange,
}) => {
  const [fullName, setFullName] = useState(user.full_name);
  const [savingName, setSavingName] = useState(false);
  const [savingPhoto, setSavingPhoto] = useState(false);
  const [savingTheme, setSavingTheme] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setFullName(user.full_name);
  }, [user.full_name]);

  const initials = user.full_name
    .split(' ')
    .filter(Boolean)
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const hasNameChange = fullName.trim() !== user.full_name;

  const handleSaveName = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = fullName.trim();
    if (trimmed.length < 2) {
      setErr('Employee name must be at least 2 characters.');
      setMsg(null);
      return;
    }
    setSavingName(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await api.updateProfile({ full_name: trimmed });
      onUserUpdated(res.user);
      setMsg('Saved to database');
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Unable to update employee name.');
    } finally {
      setSavingName(false);
    }
  };

  const handlePhotoSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      setErr('Please choose an image file (PNG, JPG, or WEBP).');
      setMsg(null);
      return;
    }

    setSavingPhoto(true);
    setErr(null);
    setMsg(null);
    try {
      const dataUrl = await resizeImageToDataUrl(file, 256);
      const res = await api.updateProfile({ avatar_data: dataUrl });
      onUserUpdated(res.user);
      setMsg('Profile photo saved');
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Failed to upload profile picture.');
    } finally {
      setSavingPhoto(false);
    }
  };

  const handleRemovePhoto = async () => {
    setSavingPhoto(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await api.updateProfile({ clear_avatar: true });
      onUserUpdated(res.user);
      setMsg('Profile photo removed');
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Failed to remove profile picture.');
    } finally {
      setSavingPhoto(false);
    }
  };

  const handleSelectTheme = async (nextMode: ThemeMode) => {
    if (nextMode === theme) return;
    setSavingTheme(true);
    setErr(null);
    try {
      await onThemeChange(nextMode);
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Unable to save theme preference.');
    } finally {
      setSavingTheme(false);
    }
  };

  return (
    <div className="max-w-5xl space-y-4">
      {err && (
        <div className="p-3.5 rounded-xl bg-[#FBECE6] border border-[#F0C8B8] text-xs text-[#A54120] font-medium">
          {err}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left Profile Card */}
        <div className="lg:col-span-7 bg-white border border-[#E6E4DC] rounded-2xl overflow-hidden">
          {/* Forest Green Profile Header */}
          <div className="bg-[#165B43] px-6 py-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              {user.avatar_data ? (
                <img
                  src={user.avatar_data}
                  alt={user.full_name}
                  className="w-16 h-16 rounded-full object-cover border-2 border-white/80 shrink-0"
                />
              ) : (
                <div
                  style={{ backgroundColor: '#FFFFFF', color: '#165B43' }}
                  className="w-16 h-16 rounded-full text-xl font-bold flex items-center justify-center shrink-0"
                >
                  {initials || <UserIcon className="w-6 h-6" />}
                </div>
              )}

              <div>
                <div className="text-base sm:text-lg font-bold text-white leading-tight">
                  {user.full_name}
                </div>
                <div className="text-xs text-white/80 mt-0.5">
                  {user.employee_id ? `Employee ID ${user.employee_id}` : user.email}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <input
                ref={fileInputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif"
                onChange={handlePhotoSelect}
                className="hidden"
              />
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={savingPhoto}
                className="px-4 py-2 rounded-lg border border-white/35 bg-white/5 hover:bg-white/15 disabled:opacity-50 text-xs font-medium text-white transition-colors"
              >
                {savingPhoto ? 'Saving...' : user.avatar_data ? 'Change photo' : 'Add photo'}
              </button>
              {user.avatar_data && (
                <button
                  type="button"
                  onClick={handleRemovePhoto}
                  disabled={savingPhoto}
                  className="px-3 py-2 rounded-lg border border-white/25 hover:bg-white/15 disabled:opacity-50 text-xs font-medium text-white/85 transition-colors"
                >
                  Remove
                </button>
              )}
            </div>
          </div>

          {/* Form Body */}
          <form onSubmit={handleSaveName} className="p-6 space-y-4">
            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1.5">
                Employee name
              </label>
              <input
                type="text"
                required
                minLength={2}
                maxLength={100}
                value={fullName}
                onChange={(e) => {
                  setFullName(e.target.value);
                  setMsg(null);
                }}
                placeholder="Enter your full name"
                className="w-full bg-white border border-[#D8D4C8] focus:border-[#165B43] rounded-lg px-3.5 py-2.5 text-sm text-[#1C1B18] focus:outline-none transition-colors"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1C1B18] mb-1.5">
                Work email
              </label>
              <input
                type="text"
                disabled
                value={user.email}
                className="w-full bg-[#EFECE4] border border-[#E6E4DC] rounded-lg px-3.5 py-2.5 text-sm text-[#5E5C54] cursor-not-allowed"
              />
              <div className="text-[11px] text-[#8E8B82] mt-1">Read-only</div>
            </div>

            <div className="border-t border-[#ECEAE3] pt-4 flex items-center justify-between gap-3">
              <span className="text-xs text-[#75726A]">
                {savingName
                  ? 'Saving...'
                  : hasNameChange
                  ? 'Unsaved changes'
                  : msg || 'No changes yet'}
              </span>
              <button
                type="submit"
                disabled={savingName || !hasNameChange}
                className={`px-4 py-2 rounded-lg text-xs font-semibold transition-colors ${
                  hasNameChange
                    ? 'bg-[#165B43] hover:bg-[#114835] text-white'
                    : 'bg-[#D7DFDA] text-[#5E6862] dark:bg-[#2A302C] dark:text-[#8E9690] cursor-not-allowed'
                }`}
              >
                {savingName ? 'Saving...' : 'Save name'}
              </button>
            </div>

            <p className="text-[11px] text-[#8E8B82] pt-0.5">
              Photos can be PNG, JPG or WEBP and are resized automatically.
            </p>
          </form>
        </div>

        {/* Right Appearance Card */}
        <div className="lg:col-span-5 bg-white border border-[#E6E4DC] rounded-2xl p-6 space-y-4">
          <div>
            <h2 className="text-sm font-bold text-[#1C1B18]">Appearance</h2>
            <p className="text-xs text-[#75726A] mt-0.5">Saved to your employee profile.</p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            {/* Light Preview Tile */}
            <button
              type="button"
              disabled={savingTheme}
              onClick={() => handleSelectTheme('light')}
              className={`text-left rounded-xl p-2.5 border transition-all ${
                theme === 'light'
                  ? 'border-[#1E5B45] ring-1 ring-[#1E5B45] bg-white'
                  : 'border-[#E6E4DC] bg-white hover:border-[#C8C4B8]'
              }`}
            >
              <div
                style={{ backgroundColor: '#EFECE6' }}
                className="h-20 rounded-lg p-2 flex gap-1.5 mb-2.5"
              >
                <div style={{ backgroundColor: '#FFFFFF' }} className="w-5 h-full rounded" />
                <div
                  style={{ backgroundColor: '#FFFFFF' }}
                  className="flex-1 rounded p-2 flex flex-col justify-between"
                >
                  <div
                    style={{ backgroundColor: '#C8C6BE' }}
                    className="w-10 h-1.5 rounded-full"
                  />
                  <div style={{ backgroundColor: '#2B8A67' }} className="w-6 h-2.5 rounded" />
                </div>
              </div>
              <div className="px-0.5">
                <div className="text-xs font-bold text-[#1C1B18]">Light</div>
                <div className="text-[11px] text-[#75726A] mt-0.5">For daytime review</div>
              </div>
            </button>

            {/* Dark Preview Tile */}
            <button
              type="button"
              disabled={savingTheme}
              onClick={() => handleSelectTheme('dark')}
              className={`text-left rounded-xl p-2.5 border transition-all ${
                theme === 'dark'
                  ? 'border-[#1E5B45] ring-1 ring-[#1E5B45] bg-white'
                  : 'border-[#E6E4DC] bg-white hover:border-[#C8C4B8]'
              }`}
            >
              <div
                style={{ backgroundColor: '#131614' }}
                className="h-20 rounded-lg p-2 flex gap-1.5 mb-2.5"
              >
                <div style={{ backgroundColor: '#1B211E' }} className="w-5 h-full rounded" />
                <div
                  style={{ backgroundColor: '#1C2320' }}
                  className="flex-1 rounded p-2 flex flex-col justify-between"
                >
                  <div
                    style={{ backgroundColor: '#4B544F' }}
                    className="w-10 h-1.5 rounded-full"
                  />
                  <div style={{ backgroundColor: '#2B8A67' }} className="w-6 h-2.5 rounded" />
                </div>
              </div>
              <div className="px-0.5">
                <div className="text-xs font-bold text-[#1C1B18]">Dark</div>
                <div className="text-[11px] text-[#75726A] mt-0.5">Easier on the eyes</div>
              </div>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
