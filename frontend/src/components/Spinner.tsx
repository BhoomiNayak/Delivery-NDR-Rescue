export default function Spinner({ size = 5 }: { size?: number }) {
  return (
    <div
      className={`w-${size} h-${size} border-2 border-gray-200 border-t-red-500 rounded-full animate-spin`}
    />
  )
}
