import { request } from '../../compartido/api/http'
import type { Actividad } from '@/compartido/types/actividades'
import type {
  Diagnostico,
  DiagnosticoCreate,
  DiagnosticoUpdate,
  SignosVitalesHistorial,
  Tratamiento,
  TratamientoCreate,
  TratamientoUpdate,
} from '@/web/types/veterinaria'

const URL = '/api/animales'

export const veterinariaApi = {
  contarAnimalesConTratamientoEnCurso: () =>
    request<number>('GET', `${URL}/metricas/animales-con-tratamiento-en-curso`),

  listarDiagnosticos: (idAnimal: number) =>
    request<Diagnostico[]>('GET', `${URL}/${idAnimal}/diagnosticos`),

  listarSignosVitales: (idAnimal: number) =>
    request<SignosVitalesHistorial[]>('GET', `${URL}/${idAnimal}/signos-vitales`),

  crearDiagnostico: (idAnimal: number, datos: DiagnosticoCreate) =>
    request<Diagnostico>('POST', `${URL}/${idAnimal}/diagnosticos`, datos),

  actualizarDiagnostico: (id: number, datos: DiagnosticoUpdate) =>
    request<Diagnostico>('PUT', `${URL}/diagnosticos/${id}`, datos),

  // Todos los tratamientos del animal (de todos sus diagnósticos) en una sola petición
  listarTratamientosDelAnimal: (idAnimal: number) =>
    request<Tratamiento[]>('GET', `${URL}/${idAnimal}/tratamientos`),

  listarTratamientos: (idDiagnostico: number) =>
    request<Tratamiento[]>('GET', `${URL}/diagnosticos/${idDiagnostico}/tratamientos`),

  crearTratamiento: (idDiagnostico: number, datos: TratamientoCreate) =>
    request<Tratamiento>('POST', `${URL}/diagnosticos/${idDiagnostico}/tratamientos`, datos),

  actualizarTratamiento: (id: number, datos: TratamientoUpdate) =>
    request<Tratamiento>('PUT', `${URL}/tratamientos/${id}`, datos),

  generarActividadesTratamiento: (id: number) =>
    request<Actividad[]>('POST', `${URL}/tratamientos/${id}/generar-actividades`),
}
