set -e
mkdir -p /home/pfe/tts_audio
cd /home/pfe/tts_audio

echo "🔊 Génération des fichiers audio TTS..."
echo "📁 Dossier: /home/pfe/tts_audio"
echo "🏋️  Messages de coaching..."
espeak -v en+m3 -s 175 -a 180 "Knees caving in! Push them out over your toes." -w knees_caving.wav
espeak -v en+m3 -s 175 -a 180 "Left and right are uneven, stay balanced!" -w asymmetry.wav
espeak -v en+m3 -s 175 -a 180 "Drive your knees outward, activate your glutes!" -w knees_out.wav
espeak -v en+m3 -s 175 -a 180 "Weight not centered, distribute evenly on both feet." -w weight_center.wav
espeak -v en+m3 -s 175 -a 180 "Back not straight! Keep your chest up and spine neutral." -w back_straight.wav
espeak -v en+m3 -s 175 -a 180 "Great form! Keep it up!" -w great_form.wav

# ── Messages système ─────────────────────────────────────────────────────────
echo "⚙️  Messages système..."
espeak -v en+m3 -s 175 -a 180 "You are warming up well, keep moving!" -w warmup.wav
espeak -v en+m3 -s 175 -a 180 "Person locked! Lets begin!" -w locked.wav
espeak -v en+m3 -s 175 -a 180 "System ready. Scan the QR code and click lock to begin." -w system_ready.wav
espeak -v en+m3 -s 175 -a 180 "Please step into the camera view." -w step_into_view.wav
espeak -v en+m3 -s 175 -a 180 "Position yourself in the center." -w center_position.wav

# ── Messages d'exercices ─────────────────────────────────────────────────────
echo "💪 Messages d'exercices..."
espeak -v en+m3 -s 175 -a 180 "Exercise changed to squat!" -w exercise_squat.wav
espeak -v en+m3 -s 175 -a 180 "Exercise changed to pushup!" -w exercise_pushup.wav
espeak -v en+m3 -s 175 -a 180 "Exercise changed to lunge!" -w exercise_lunge.wav
espeak -v en+m3 -s 175 -a 180 "Exercise changed to plank!" -w exercise_plank.wav
echo "🏁 Messages de session..."
espeak -v en+m3 -s 175 -a 180 "Session complete! Great work!" -w session_complete.wav
espeak -v en+m3 -s 175 -a 180 "Session paused." -w session_paused.wav
espeak -v en+m3 -s 175 -a 180 "Session resumed." -w session_resumed.wav
espeak -v en+m3 -s 175 -a 180 "Goodbye!" -w goodbye.wav

# ── Messages d'encouragement ─────────────────────────────────────────────────
echo "🎉 Messages d'encouragement..."
espeak -v en+m3 -s 175 -a 180 "Excellent work!" -w excellent.wav
espeak -v en+m3 -s 175 -a 180 "Keep going!" -w keep_going.wav
espeak -v en+m3 -s 175 -a 180 "You're doing great!" -w doing_great.wav
espeak -v en+m3 -s 175 -a 180 "Push through!" -w push_through.wav
espeak -v en+m3 -s 175 -a 180 "Almost there!" -w almost_there.wav

# ── Compteurs de répétitions (1-30) ──────────────────────────────────────────
echo "🔢 Compteurs de répétitions (1-30)..."
for i in $(seq 1 30); do
  espeak -v en+m3 -s 175 "Rep $i complete!" -w rep_$i.wav
  if [ $((i % 5)) -eq 0 ]; then
    echo "   → Rep $i généré"
  fi
done

# ── Messages d'erreur ────────────────────────────────────────────────────────
echo "⚠️  Messages d'erreur..."
espeak -v en+m3 -s 175 -a 180 "Camera error detected." -w camera_error.wav
espeak -v en+m3 -s 175 -a 180 "System error, please restart." -w system_error.wav
espeak -v en+m3 -s 175 -a 180 "No person detected." -w no_person.wav

# ── Vérification ─────────────────────────────────────────────────────────────
echo ""
echo "✅ Génération terminée !"
echo "📊 Fichiers créés: $(ls -1 *.wav | wc -l)"
echo "💾 Taille totale: $(du -sh . | cut -f1)"
echo ""
echo "📋 Liste des fichiers:"
ls -la *.wav | head -10
echo "   ... ($(ls -1 *.wav | wc -l) fichiers au total)"
echo ""
echo "🎵 Test audio (HDMI):"
echo "paplay asymmetry.wav"
