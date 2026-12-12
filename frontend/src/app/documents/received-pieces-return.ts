import { PieceRecue } from '../api/models/piece-recue';

export interface ReceivedPiecesReturn {
  pieceId: string;
  reference: string;
  unit: string;
  status: PieceRecue['statut'] | '';
  pages: number;
  scrollTop: number;
  pinned: boolean;
}

export interface ReceivedPiecesNavigation {
  receivedPieces?: ReceivedPiecesReturn;
}
