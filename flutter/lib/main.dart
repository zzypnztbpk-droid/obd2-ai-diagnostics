import 'package:flutter/material.dart';

void main() {
  runApp(const ObdAiApp());
}

class ObdAiApp extends StatelessWidget {
  const ObdAiApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'OBD2 AI',
      theme: ThemeData.dark(useMaterial3: true),
      home: const HomeScreen(),
    );
  }
}

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  String status = 'Не подключено';
  List<String> dtcs = [];
  String aiReport = '';

  void connectDemo() {
    setState(() {
      status = 'Демо-режим';
      dtcs = ['P0420', 'P0171'];
      aiReport = 'Катализатор и бедная смесь. Проверить лямбда-зонды и подсос воздуха.';
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('OBD2 AI Diagnostics')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Статус: $status', style: const TextStyle(fontSize: 18)),
            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: connectDemo,
              child: const Text('Демо-подключение'),
            ),
            const SizedBox(height: 24),
            const Text('Коды ошибок:', style: TextStyle(fontWeight: FontWeight.bold)),
            ...dtcs.map((c) => Text('• $c')),
            const SizedBox(height: 24),
            const Text('Заключение ИИ:', style: TextStyle(fontWeight: FontWeight.bold)),
            Text(aiReport),
          ],
        ),
      ),
    );
  }
}
