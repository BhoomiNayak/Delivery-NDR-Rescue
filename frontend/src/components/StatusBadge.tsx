const COLORS: Record<string, string> = {
  contacted:            'bg-blue-100 text-blue-700',
  collecting:           'bg-yellow-100 text-yellow-700',
  awaiting_confirmation:'bg-orange-100 text-orange-700',
  applying:             'bg-purple-100 text-purple-700',
  verified:             'bg-green-100 text-green-700',
  opted_out:            'bg-gray-100 text-gray-500',
  closed:               'bg-gray-100 text-gray-500',
  handed_off:           'bg-red-100 text-red-700',
  human_owned:          'bg-indigo-100 text-indigo-700',
  pending:              'bg-yellow-100 text-yellow-600',
  confirmed:            'bg-blue-100 text-blue-700',
  dispatched:           'bg-purple-100 text-purple-700',
  failed:               'bg-red-100 text-red-700',
  cancelled:            'bg-gray-100 text-gray-400',
}

export default function StatusBadge({ label }: { label: string }) {
  const cls = COLORS[label] ?? 'bg-gray-100 text-gray-600'
  return (
    <span className={`badge inline-flex items-center text-xs font-medium px-2 py-0.5 rounded-full ${cls}`}>
      {label.replace(/_/g, ' ')}
    </span>
  )
}
