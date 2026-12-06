import { useEffect, useRef, useState } from 'react'
import type { SyntheticEvent } from 'react'
import type { ApiKeys } from '../lib/keys'
import type { CloudVendor, ProviderInfo } from '../lib/types'
import { CloseIcon } from './icons'

interface ApiKeysDialogProps {
  vendors: CloudVendor[]
  keys: ApiKeys
  status: Record<string, ProviderInfo>
  /** Checks the key and stores it; throws when the key does not work. */
  onAdd: (vendor: CloudVendor, key: string, remember: boolean) => Promise<void>
  onRemove: (name: string) => void
  onClose: () => void
}

interface VendorRowProps {
  vendor: CloudVendor
  stored: boolean
  info: ProviderInfo | undefined
  remember: boolean
  onAdd: ApiKeysDialogProps['onAdd']
  onRemove: ApiKeysDialogProps['onRemove']
}

function stateText(info: ProviderInfo | undefined): string {
  if (!info) return 'Checking the key…'
  if (!info.reachable) return 'Key saved, but the provider is not working right now.'
  return `Key saved · ${info.models.length} models`
}

function VendorRow({ vendor, stored, info, remember, onAdd, onRemove }: VendorRowProps) {
  const [value, setValue] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputId = `key-${vendor.name}`

  async function submit(event: SyntheticEvent) {
    event.preventDefault()
    const key = value.trim()
    if (!key || busy) return
    setBusy(true)
    setError(null)
    try {
      await onAdd(vendor, key, remember)
      setValue('')
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Checking the key failed.')
    } finally {
      setBusy(false)
    }
  }

  const problem = error ?? (stored && info && !info.reachable ? info.detail : null)

  return (
    <section className="keys-dialog__vendor" aria-label={vendor.label}>
      <div className="keys-dialog__title">
        {stored ? <span>{vendor.label}</span> : <label htmlFor={inputId}>{vendor.label}</label>}
        <a href={vendor.key_url} target="_blank" rel="noreferrer">
          Create a key
        </a>
      </div>

      {stored ? (
        <div className="keys-dialog__row">
          <span className="keys-dialog__state" role="status">
            {stateText(info)}
          </span>
          <button
            type="button"
            className="ghost-btn"
            onClick={() => onRemove(vendor.name)}
            aria-label={`Remove the key for ${vendor.label}`}
          >
            Remove
          </button>
        </div>
      ) : (
        <form className="keys-dialog__row" onSubmit={(event) => void submit(event)}>
          <input
            id={inputId}
            type="password"
            value={value}
            placeholder="Paste your API key"
            autoComplete="off"
            spellCheck={false}
            onChange={(event) => setValue(event.target.value)}
          />
          <button type="submit" className="ghost-btn" disabled={busy || !value.trim()}>
            {busy ? 'Checking…' : 'Save'}
          </button>
        </form>
      )}

      {problem && (
        <p className="keys-dialog__error" role="alert">
          {problem}
        </p>
      )}
    </section>
  )
}

/** Where the user enters their own API keys for cloud providers. */
export function ApiKeysDialog({
  vendors,
  keys,
  status,
  onAdd,
  onRemove,
  onClose,
}: ApiKeysDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [remember, setRemember] = useState(false)

  useEffect(() => {
    // showModal gives the backdrop, the focus trap and closing with Escape.
    if (!dialogRef.current?.open) dialogRef.current?.showModal()
  }, [])

  return (
    <dialog
      ref={dialogRef}
      className="view-dialog keys-dialog"
      aria-labelledby="keys-dialog-title"
      onClose={onClose}
      onClick={(event) => {
        // Only a click on the backdrop has the dialog itself as target.
        if (event.target === event.currentTarget) event.currentTarget.close()
      }}
    >
      <div className="view-dialog__inner">
        <header className="view-dialog__head">
          <h2 id="keys-dialog-title">API keys</h2>
          <button
            type="button"
            className="icon-btn"
            onClick={() => dialogRef.current?.close()}
            aria-label="Close"
            title="Close"
          >
            <CloseIcon size={17} />
          </button>
        </header>

        <div className="view-dialog__body">
          <p>
            Use a cloud model with your own key; the costs go to your account. The key stays in this
            browser. The server passes it on to the provider and does not store it.
          </p>
          <label className="keys-dialog__remember">
            <input
              type="checkbox"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
            />
            Remember new keys on this device (not on a shared computer)
          </label>

          {vendors.length === 0 && <p role="status">The list of providers could not be loaded.</p>}
          {vendors.map((vendor) => (
            <VendorRow
              key={vendor.name}
              vendor={vendor}
              stored={vendor.name in keys}
              info={status[vendor.name]}
              remember={remember}
              onAdd={onAdd}
              onRemove={onRemove}
            />
          ))}
        </div>

        <footer className="view-dialog__foot">
          <span>Without “remember” the key is gone when you close the tab.</span>
          <button
            type="button"
            className="view-dialog__done"
            onClick={() => dialogRef.current?.close()}
          >
            Done
          </button>
        </footer>
      </div>
    </dialog>
  )
}
