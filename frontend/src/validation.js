// Upload and editing accept the same optional fields.
export function scanDetails(form) {
  const patient_name = form.get('patient_name').trim().replace(/\s+/g, ' ')
  const notes = form.get('notes').trim()
  if (patient_name && !/^[A-Za-z][A-Za-z .'-]*$/.test(patient_name)) {
    throw { fields: { patient_name: 'Start with a letter. Use letters, spaces, dots, hyphens, or apostrophes.' } }
  }
  return { patient_name, notes }
}
