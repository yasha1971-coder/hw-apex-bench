
bench-explicit:     file format elf64-x86-64


Disassembly of section .init:

Disassembly of section .plt:

Disassembly of section .text:

000000000040d210 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)>:
  40d210:	f3 0f 1e fa          	endbr64
  40d214:	55                   	push   rbp
  40d215:	49 89 f1             	mov    r9,rsi
  40d218:	48 89 e5             	mov    rbp,rsp
  40d21b:	41 57                	push   r15
  40d21d:	41 56                	push   r14
  40d21f:	41 55                	push   r13
  40d221:	41 54                	push   r12
  40d223:	53                   	push   rbx
  40d224:	48 83 e4 e0          	and    rsp,0xffffffffffffffe0
  40d228:	48 81 ec a0 00 00 00 	sub    rsp,0xa0
  40d22f:	48 83 fe 43          	cmp    rsi,0x43
  40d233:	0f 86 b8 06 00 00    	jbe    40d8f1 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x6e1>
  40d239:	c6 84 24 8f 00 00 00 	mov    BYTE PTR [rsp+0x8f],0x0
  40d240:	00
  40d241:	49 89 ff             	mov    r15,rdi
  40d244:	48 b8 41 43 45 50 58 	movabs rax,0x325850454341
  40d24b:	32 00 00
  40d24e:	48 39 07             	cmp    QWORD PTR [rdi],rax
  40d251:	75 06                	jne    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d253:	83 7f 08 03          	cmp    DWORD PTR [rdi+0x8],0x3
  40d257:	74 17                	je     40d270 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x60>
  40d259:	0f b6 84 24 8f 00 00 	movzx  eax,BYTE PTR [rsp+0x8f]
  40d260:	00
  40d261:	48 8d 65 d8          	lea    rsp,[rbp-0x28]
  40d265:	5b                   	pop    rbx
  40d266:	41 5c                	pop    r12
  40d268:	41 5d                	pop    r13
  40d26a:	41 5e                	pop    r14
  40d26c:	41 5f                	pop    r15
  40d26e:	5d                   	pop    rbp
  40d26f:	c3                   	ret
  40d270:	49 8b 5f 0c          	mov    rbx,QWORD PTR [r15+0xc]
  40d274:	45 8b 77 18          	mov    r14d,DWORD PTR [r15+0x18]
  40d278:	48 89 d7             	mov    rdi,rdx
  40d27b:	48 89 ce             	mov    rsi,rcx
  40d27e:	49 83 7f 34 00       	cmp    QWORD PTR [r15+0x34],0x0
  40d283:	41 8b 57 14          	mov    edx,DWORD PTR [r15+0x14]
  40d287:	41 8b 4f 24          	mov    ecx,DWORD PTR [r15+0x24]
  40d28b:	45 8b 5f 28          	mov    r11d,DWORD PTR [r15+0x28]
  40d28f:	48 89 9c 24 90 00 00 	mov    QWORD PTR [rsp+0x90],rbx
  40d296:	00
  40d297:	44 89 b4 24 88 00 00 	mov    DWORD PTR [rsp+0x88],r14d
  40d29e:	00
  40d29f:	4d 8b 57 2c          	mov    r10,QWORD PTR [r15+0x2c]
  40d2a3:	75 b4                	jne    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d2a5:	49 83 7f 3c 00       	cmp    QWORD PTR [r15+0x3c],0x0
  40d2aa:	0f 95 c0             	setne  al
  40d2ad:	83 f9 01             	cmp    ecx,0x1
  40d2b0:	0f 95 c1             	setne  cl
  40d2b3:	09 c8                	or     eax,ecx
  40d2b5:	41 8d 4b fc          	lea    ecx,[r11-0x4]
  40d2b9:	83 f9 1c             	cmp    ecx,0x1c
  40d2bc:	0f 97 c1             	seta   cl
  40d2bf:	08 c8                	or     al,cl
  40d2c1:	75 96                	jne    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d2c3:	8d 42 ff             	lea    eax,[rdx-0x1]
  40d2c6:	3d ff ff 0f 00       	cmp    eax,0xfffff
  40d2cb:	0f 97 c0             	seta   al
  40d2ce:	45 85 f6             	test   r14d,r14d
  40d2d1:	0f 94 c1             	sete   cl
  40d2d4:	09 c8                	or     eax,ecx
  40d2d6:	48 85 db             	test   rbx,rbx
  40d2d9:	0f 94 c1             	sete   cl
  40d2dc:	08 c8                	or     al,cl
  40d2de:	88 84 24 8f 00 00 00 	mov    BYTE PTR [rsp+0x8f],al
  40d2e5:	0f 85 06 06 00 00    	jne    40d8f1 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x6e1>
  40d2eb:	44 89 f1             	mov    ecx,r14d
  40d2ee:	48 89 d0             	mov    rax,rdx
  40d2f1:	48 89 94 24 80 00 00 	mov    QWORD PTR [rsp+0x80],rdx
  40d2f8:	00
  40d2f9:	48 0f af c1          	imul   rax,rcx
  40d2fd:	48 39 c3             	cmp    rbx,rax
  40d300:	0f 87 53 ff ff ff    	ja     40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d306:	41 8d 46 ff          	lea    eax,[r14-0x1]
  40d30a:	48 0f af c2          	imul   rax,rdx
  40d30e:	48 39 c3             	cmp    rbx,rax
  40d311:	0f 86 42 ff ff ff    	jbe    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d317:	48 ba 5f 43 79 0d e5 	movabs rdx,0xd79435e50d79435f
  40d31e:	35 94 d7
  40d321:	4c 89 d0             	mov    rax,r10
  40d324:	48 f7 e2             	mul    rdx
  40d327:	48 c1 ea 06          	shr    rdx,0x6
  40d32b:	48 39 d1             	cmp    rcx,rdx
  40d32e:	0f 87 25 ff ff ff    	ja     40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d334:	48 8d 04 cd 08 00 00 	lea    rax,[rcx*8+0x8]
  40d33b:	00
  40d33c:	48 8d 50 44          	lea    rdx,[rax+0x44]
  40d340:	48 89 54 24 78       	mov    QWORD PTR [rsp+0x78],rdx
  40d345:	49 39 d1             	cmp    r9,rdx
  40d348:	0f 82 0b ff ff ff    	jb     40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d34e:	49 29 d1             	sub    r9,rdx
  40d351:	4d 39 d1             	cmp    r9,r10
  40d354:	0f 82 ff fe ff ff    	jb     40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d35a:	4d 8b 47 44          	mov    r8,QWORD PTR [r15+0x44]
  40d35e:	4d 85 c0             	test   r8,r8
  40d361:	0f 85 f2 fe ff ff    	jne    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d367:	4d 39 54 07 3c       	cmp    QWORD PTR [r15+rax*1+0x3c],r10
  40d36c:	0f 85 e7 fe ff ff    	jne    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d372:	4d 8b 4f 4c          	mov    r9,QWORD PTR [r15+0x4c]
  40d376:	31 d2                	xor    edx,edx
  40d378:	b8 01 00 00 00       	mov    eax,0x1
  40d37d:	eb 04                	jmp    40d383 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x173>
  40d37f:	90                   	nop
  40d380:	4d 89 d1             	mov    r9,r10
  40d383:	4d 89 ca             	mov    r10,r9
  40d386:	49 29 d2             	sub    r10,rdx
  40d389:	49 83 fa 4b          	cmp    r10,0x4b
  40d38d:	0f 86 c6 fe ff ff    	jbe    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d393:	48 ff c0             	inc    rax
  40d396:	48 39 c8             	cmp    rax,rcx
  40d399:	77 12                	ja     40d3ad <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x19d>
  40d39b:	4d 8b 54 c7 44       	mov    r10,QWORD PTR [r15+rax*8+0x44]
  40d3a0:	4c 89 ca             	mov    rdx,r9
  40d3a3:	4d 39 ca             	cmp    r10,r9
  40d3a6:	73 d8                	jae    40d380 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x170>
  40d3a8:	e9 ac fe ff ff       	jmp    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d3ad:	48 3b b4 24 90 00 00 	cmp    rsi,QWORD PTR [rsp+0x90]
  40d3b4:	00
  40d3b5:	0f 85 9e fe ff ff    	jne    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d3bb:	41 83 fb 05          	cmp    r11d,0x5
  40d3bf:	0f 85 94 fe ff ff    	jne    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d3c5:	4c 89 7c 24 70       	mov    QWORD PTR [rsp+0x70],r15
  40d3ca:	49 89 fe             	mov    r14,rdi
  40d3cd:	4d 89 c7             	mov    r15,r8
  40d3d0:	48 8b 5c 24 70       	mov    rbx,QWORD PTR [rsp+0x70]
  40d3d5:	4a 8b 54 fb 4c       	mov    rdx,QWORD PTR [rbx+r15*8+0x4c]
  40d3da:	4a 8b 44 fb 44       	mov    rax,QWORD PTR [rbx+r15*8+0x44]
  40d3df:	48 89 94 24 98 00 00 	mov    QWORD PTR [rsp+0x98],rdx
  40d3e6:	00
  40d3e7:	48 29 c2             	sub    rdx,rax
  40d3ea:	48 83 fa 4b          	cmp    rdx,0x4b
  40d3ee:	0f 86 65 fe ff ff    	jbe    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d3f4:	48 03 44 24 78       	add    rax,QWORD PTR [rsp+0x78]
  40d3f9:	48 01 d8             	add    rax,rbx
  40d3fc:	8b 08                	mov    ecx,DWORD PTR [rax]
  40d3fe:	8b 58 08             	mov    ebx,DWORD PTR [rax+0x8]
  40d401:	48 8d 34 8d 0c 00 00 	lea    rsi,[rcx*4+0xc]
  40d408:	00
  40d409:	8b 48 04             	mov    ecx,DWORD PTR [rax+0x4]
  40d40c:	89 5c 24 6c          	mov    DWORD PTR [rsp+0x6c],ebx
  40d410:	48 8d 7c 0e 40       	lea    rdi,[rsi+rcx*1+0x40]
  40d415:	48 39 fa             	cmp    rdx,rdi
  40d418:	0f 82 3b fe ff ff    	jb     40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d41e:	4c 8d 14 30          	lea    r10,[rax+rsi*1]
  40d422:	4c 8d 5c 10 c0       	lea    r11,[rax+rdx*1-0x40]
  40d427:	48 8b 94 24 80 00 00 	mov    rdx,QWORD PTR [rsp+0x80]
  40d42e:	00
  40d42f:	4c 89 f3             	mov    rbx,r14
  40d432:	4c 8d 60 0c          	lea    r12,[rax+0xc]
  40d436:	48 8b 84 24 90 00 00 	mov    rax,QWORD PTR [rsp+0x90]
  40d43d:	00
  40d43e:	4d 8d 2c 0a          	lea    r13,[r10+rcx*1]
  40d442:	4c 89 54 24 60       	mov    QWORD PTR [rsp+0x60],r10
  40d447:	4c 89 6c 24 58       	mov    QWORD PTR [rsp+0x58],r13
  40d44c:	48 39 c2             	cmp    rdx,rax
  40d44f:	48 0f 46 c2          	cmovbe rax,rdx
  40d453:	4c 01 f0             	add    rax,r14
  40d456:	48 89 84 24 98 00 00 	mov    QWORD PTR [rsp+0x98],rax
  40d45d:	00
  40d45e:	4d 39 e2             	cmp    r10,r12
  40d461:	0f 86 7f 03 00 00    	jbe    40d7e6 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5d6>
  40d467:	48 8b 84 24 98 00 00 	mov    rax,QWORD PTR [rsp+0x98]
  40d46e:	00
  40d46f:	4c 89 d6             	mov    rsi,r10
  40d472:	4c 29 e6             	sub    rsi,r12
  40d475:	48 29 d8             	sub    rax,rbx
  40d478:	48 c1 ee 04          	shr    rsi,0x4
  40d47c:	48 83 f8 1f          	cmp    rax,0x1f
  40d480:	0f 87 7a 01 00 00    	ja     40d600 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x3f0>
  40d486:	4d 39 eb             	cmp    r11,r13
  40d489:	0f 82 69 03 00 00    	jb     40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d48f:	45 8b 04 24          	mov    r8d,DWORD PTR [r12]
  40d493:	44 89 c0             	mov    eax,r8d
  40d496:	83 e0 3f             	and    eax,0x3f
  40d499:	83 f8 3f             	cmp    eax,0x3f
  40d49c:	0f 84 c1 03 00 00    	je     40d863 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x653>
  40d4a2:	4c 89 da             	mov    rdx,r11
  40d4a5:	89 c1                	mov    ecx,eax
  40d4a7:	4c 29 ea             	sub    rdx,r13
  40d4aa:	48 39 ca             	cmp    rdx,rcx
  40d4ad:	0f 82 45 03 00 00    	jb     40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d4b3:	48 8b 94 24 98 00 00 	mov    rdx,QWORD PTR [rsp+0x98]
  40d4ba:	00
  40d4bb:	48 29 da             	sub    rdx,rbx
  40d4be:	48 39 d1             	cmp    rcx,rdx
  40d4c1:	0f 87 31 03 00 00    	ja     40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d4c7:	48 8d 71 20          	lea    rsi,[rcx+0x20]
  40d4cb:	48 39 f2             	cmp    rdx,rsi
  40d4ce:	0f 83 d3 03 00 00    	jae    40d8a7 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x697>
  40d4d4:	48 89 ca             	mov    rdx,rcx
  40d4d7:	4c 89 ee             	mov    rsi,r13
  40d4da:	48 89 df             	mov    rdi,rbx
  40d4dd:	4c 89 5c 24 38       	mov    QWORD PTR [rsp+0x38],r11
  40d4e2:	4c 89 54 24 40       	mov    QWORD PTR [rsp+0x40],r10
  40d4e7:	44 89 44 24 48       	mov    DWORD PTR [rsp+0x48],r8d
  40d4ec:	48 89 4c 24 50       	mov    QWORD PTR [rsp+0x50],rcx
  40d4f1:	c5 f8 77             	vzeroupper
  40d4f4:	e8 77 3b ff ff       	call   401070 <_init+0x70>
  40d4f9:	4c 8b 5c 24 38       	mov    r11,QWORD PTR [rsp+0x38]
  40d4fe:	4c 8b 54 24 40       	mov    r10,QWORD PTR [rsp+0x40]
  40d503:	44 8b 44 24 48       	mov    r8d,DWORD PTR [rsp+0x48]
  40d508:	48 8b 4c 24 50       	mov    rcx,QWORD PTR [rsp+0x50]
  40d50d:	44 89 c0             	mov    eax,r8d
  40d510:	48 01 cb             	add    rbx,rcx
  40d513:	c1 e8 0c             	shr    eax,0xc
  40d516:	8d 50 40             	lea    edx,[rax+0x40]
  40d519:	48 89 d8             	mov    rax,rbx
  40d51c:	4c 29 f0             	sub    rax,r14
  40d51f:	89 54 24 40          	mov    DWORD PTR [rsp+0x40],edx
  40d523:	48 89 54 24 48       	mov    QWORD PTR [rsp+0x48],rdx
  40d528:	48 39 d0             	cmp    rax,rdx
  40d52b:	0f 82 c7 02 00 00    	jb     40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d531:	44 89 c0             	mov    eax,r8d
  40d534:	c1 e8 06             	shr    eax,0x6
  40d537:	83 e0 3f             	and    eax,0x3f
  40d53a:	8d 50 05             	lea    edx,[rax+0x5]
  40d53d:	89 54 24 50          	mov    DWORD PTR [rsp+0x50],edx
  40d541:	83 f8 3f             	cmp    eax,0x3f
  40d544:	0f 84 b4 03 00 00    	je     40d8fe <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x6ee>
  40d54a:	48 8b 84 24 98 00 00 	mov    rax,QWORD PTR [rsp+0x98]
  40d551:	00
  40d552:	8b 54 24 50          	mov    edx,DWORD PTR [rsp+0x50]
  40d556:	48 29 d8             	sub    rax,rbx
  40d559:	48 89 54 24 38       	mov    QWORD PTR [rsp+0x38],rdx
  40d55e:	48 39 d0             	cmp    rax,rdx
  40d561:	0f 82 91 02 00 00    	jb     40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d567:	48 83 c2 20          	add    rdx,0x20
  40d56b:	45 31 c9             	xor    r9d,r9d
  40d56e:	48 39 d0             	cmp    rax,rdx
  40d571:	0f 83 c5 03 00 00    	jae    40d93c <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x72c>
  40d577:	4c 89 64 24 20       	mov    QWORD PTR [rsp+0x20],r12
  40d57c:	49 89 dc             	mov    r12,rbx
  40d57f:	44 89 cb             	mov    ebx,r9d
  40d582:	4c 89 54 24 30       	mov    QWORD PTR [rsp+0x30],r10
  40d587:	4c 89 5c 24 28       	mov    QWORD PTR [rsp+0x28],r11
  40d58c:	48 89 4c 24 18       	mov    QWORD PTR [rsp+0x18],rcx
  40d591:	4c 89 6c 24 10       	mov    QWORD PTR [rsp+0x10],r13
  40d596:	c5 f8 77             	vzeroupper
  40d599:	8b 4c 24 50          	mov    ecx,DWORD PTR [rsp+0x50]
  40d59d:	8b 44 24 40          	mov    eax,DWORD PTR [rsp+0x40]
  40d5a1:	29 d9                	sub    ecx,ebx
  40d5a3:	39 c1                	cmp    ecx,eax
  40d5a5:	41 89 cd             	mov    r13d,ecx
  40d5a8:	44 0f 47 e8          	cmova  r13d,eax
  40d5ac:	89 d8                	mov    eax,ebx
  40d5ae:	49 8d 3c 04          	lea    rdi,[r12+rax*1]
  40d5b2:	48 2b 44 24 48       	sub    rax,QWORD PTR [rsp+0x48]
  40d5b7:	44 89 ea             	mov    edx,r13d
  40d5ba:	49 8d 34 04          	lea    rsi,[r12+rax*1]
  40d5be:	44 01 eb             	add    ebx,r13d
  40d5c1:	e8 aa 3a ff ff       	call   401070 <_init+0x70>
  40d5c6:	3b 5c 24 50          	cmp    ebx,DWORD PTR [rsp+0x50]
  40d5ca:	72 cd                	jb     40d599 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x389>
  40d5cc:	4c 89 e3             	mov    rbx,r12
  40d5cf:	4c 8b 54 24 30       	mov    r10,QWORD PTR [rsp+0x30]
  40d5d4:	4c 8b 5c 24 28       	mov    r11,QWORD PTR [rsp+0x28]
  40d5d9:	48 8b 4c 24 18       	mov    rcx,QWORD PTR [rsp+0x18]
  40d5de:	4c 8b 64 24 20       	mov    r12,QWORD PTR [rsp+0x20]
  40d5e3:	4c 8b 6c 24 10       	mov    r13,QWORD PTR [rsp+0x10]
  40d5e8:	49 83 c4 04          	add    r12,0x4
  40d5ec:	49 01 cd             	add    r13,rcx
  40d5ef:	48 03 5c 24 38       	add    rbx,QWORD PTR [rsp+0x38]
  40d5f4:	e9 65 fe ff ff       	jmp    40d45e <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x24e>
  40d5f9:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40d600:	48 8d 50 e1          	lea    rdx,[rax-0x1f]
  40d604:	4c 89 d9             	mov    rcx,r11
  40d607:	48 b8 ab aa aa aa aa 	movabs rax,0xaaaaaaaaaaaaaaab
  40d60e:	aa aa aa
  40d611:	48 f7 e2             	mul    rdx
  40d614:	4c 29 e9             	sub    rcx,r13
  40d617:	48 83 c1 40          	add    rcx,0x40
  40d61b:	48 c1 e9 06          	shr    rcx,0x6
  40d61f:	48 c1 ea 07          	shr    rdx,0x7
  40d623:	48 39 d1             	cmp    rcx,rdx
  40d626:	48 0f 47 ca          	cmova  rcx,rdx
  40d62a:	48 39 f1             	cmp    rcx,rsi
  40d62d:	48 0f 47 ce          	cmova  rcx,rsi
  40d631:	48 c1 e1 04          	shl    rcx,0x4
  40d635:	49 8d 14 0c          	lea    rdx,[r12+rcx*1]
  40d639:	4c 39 e2             	cmp    rdx,r12
  40d63c:	0f 86 44 fe ff ff    	jbe    40d486 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x276>
  40d642:	41 8b 04 24          	mov    eax,DWORD PTR [r12]
  40d646:	89 c1                	mov    ecx,eax
  40d648:	89 c6                	mov    esi,eax
  40d64a:	c1 e8 0c             	shr    eax,0xc
  40d64d:	c1 e9 06             	shr    ecx,0x6
  40d650:	83 e6 3f             	and    esi,0x3f
  40d653:	83 c0 40             	add    eax,0x40
  40d656:	83 e1 3f             	and    ecx,0x3f
  40d659:	83 c1 05             	add    ecx,0x5
  40d65c:	83 fe 10             	cmp    esi,0x10
  40d65f:	0f 87 73 01 00 00    	ja     40d7d8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5c8>
  40d665:	83 f9 20             	cmp    ecx,0x20
  40d668:	0f 87 6a 01 00 00    	ja     40d7d8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5c8>
  40d66e:	48 89 df             	mov    rdi,rbx
  40d671:	4c 29 f7             	sub    rdi,r14
  40d674:	48 01 f7             	add    rdi,rsi
  40d677:	48 39 c7             	cmp    rdi,rax
  40d67a:	0f 82 58 01 00 00    	jb     40d7d8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5c8>
  40d680:	c4 c1 7a 6f 45 00    	vmovdqu xmm0,XMMWORD PTR [r13+0x0]
  40d686:	49 01 f5             	add    r13,rsi
  40d689:	c5 fa 7f 03          	vmovdqu XMMWORD PTR [rbx],xmm0
  40d68d:	48 01 f3             	add    rbx,rsi
  40d690:	48 89 de             	mov    rsi,rbx
  40d693:	48 29 c6             	sub    rsi,rax
  40d696:	c5 fe 6f 0e          	vmovdqu ymm1,YMMWORD PTR [rsi]
  40d69a:	49 8d 74 24 04       	lea    rsi,[r12+0x4]
  40d69f:	c5 fe 7f 0b          	vmovdqu YMMWORD PTR [rbx],ymm1
  40d6a3:	41 8b 44 24 04       	mov    eax,DWORD PTR [r12+0x4]
  40d6a8:	48 01 cb             	add    rbx,rcx
  40d6ab:	89 c1                	mov    ecx,eax
  40d6ad:	89 c7                	mov    edi,eax
  40d6af:	c1 e8 0c             	shr    eax,0xc
  40d6b2:	c1 e9 06             	shr    ecx,0x6
  40d6b5:	83 e7 3f             	and    edi,0x3f
  40d6b8:	83 c0 40             	add    eax,0x40
  40d6bb:	83 e1 3f             	and    ecx,0x3f
  40d6be:	83 c1 05             	add    ecx,0x5
  40d6c1:	83 ff 10             	cmp    edi,0x10
  40d6c4:	0f 87 36 01 00 00    	ja     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d6ca:	83 f9 20             	cmp    ecx,0x20
  40d6cd:	0f 87 2d 01 00 00    	ja     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d6d3:	49 89 d8             	mov    r8,rbx
  40d6d6:	4d 29 f0             	sub    r8,r14
  40d6d9:	49 01 f8             	add    r8,rdi
  40d6dc:	49 39 c0             	cmp    r8,rax
  40d6df:	0f 82 1b 01 00 00    	jb     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d6e5:	c4 c1 7a 6f 55 00    	vmovdqu xmm2,XMMWORD PTR [r13+0x0]
  40d6eb:	49 01 fd             	add    r13,rdi
  40d6ee:	c5 fa 7f 13          	vmovdqu XMMWORD PTR [rbx],xmm2
  40d6f2:	48 01 fb             	add    rbx,rdi
  40d6f5:	48 89 de             	mov    rsi,rbx
  40d6f8:	48 29 c6             	sub    rsi,rax
  40d6fb:	c5 fe 6f 1e          	vmovdqu ymm3,YMMWORD PTR [rsi]
  40d6ff:	49 8d 74 24 08       	lea    rsi,[r12+0x8]
  40d704:	c5 fe 7f 1b          	vmovdqu YMMWORD PTR [rbx],ymm3
  40d708:	41 8b 44 24 08       	mov    eax,DWORD PTR [r12+0x8]
  40d70d:	48 01 cb             	add    rbx,rcx
  40d710:	89 c1                	mov    ecx,eax
  40d712:	89 c7                	mov    edi,eax
  40d714:	c1 e8 0c             	shr    eax,0xc
  40d717:	c1 e9 06             	shr    ecx,0x6
  40d71a:	83 e7 3f             	and    edi,0x3f
  40d71d:	83 c0 40             	add    eax,0x40
  40d720:	83 e1 3f             	and    ecx,0x3f
  40d723:	83 c1 05             	add    ecx,0x5
  40d726:	83 ff 10             	cmp    edi,0x10
  40d729:	0f 87 d1 00 00 00    	ja     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d72f:	83 f9 20             	cmp    ecx,0x20
  40d732:	0f 87 c8 00 00 00    	ja     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d738:	49 89 d8             	mov    r8,rbx
  40d73b:	4d 29 f0             	sub    r8,r14
  40d73e:	49 01 f8             	add    r8,rdi
  40d741:	49 39 c0             	cmp    r8,rax
  40d744:	0f 82 b6 00 00 00    	jb     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d74a:	c4 c1 7a 6f 65 00    	vmovdqu xmm4,XMMWORD PTR [r13+0x0]
  40d750:	49 01 fd             	add    r13,rdi
  40d753:	c5 fa 7f 23          	vmovdqu XMMWORD PTR [rbx],xmm4
  40d757:	48 01 fb             	add    rbx,rdi
  40d75a:	48 89 de             	mov    rsi,rbx
  40d75d:	48 29 c6             	sub    rsi,rax
  40d760:	c5 fe 6f 2e          	vmovdqu ymm5,YMMWORD PTR [rsi]
  40d764:	49 8d 74 24 0c       	lea    rsi,[r12+0xc]
  40d769:	c5 fe 7f 2b          	vmovdqu YMMWORD PTR [rbx],ymm5
  40d76d:	41 8b 44 24 0c       	mov    eax,DWORD PTR [r12+0xc]
  40d772:	48 01 cb             	add    rbx,rcx
  40d775:	89 c1                	mov    ecx,eax
  40d777:	89 c7                	mov    edi,eax
  40d779:	c1 e8 0c             	shr    eax,0xc
  40d77c:	c1 e9 06             	shr    ecx,0x6
  40d77f:	83 e7 3f             	and    edi,0x3f
  40d782:	83 c0 40             	add    eax,0x40
  40d785:	83 e1 3f             	and    ecx,0x3f
  40d788:	83 c1 05             	add    ecx,0x5
  40d78b:	83 ff 10             	cmp    edi,0x10
  40d78e:	77 70                	ja     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d790:	83 f9 20             	cmp    ecx,0x20
  40d793:	77 6b                	ja     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d795:	49 89 d8             	mov    r8,rbx
  40d798:	4d 29 f0             	sub    r8,r14
  40d79b:	49 01 f8             	add    r8,rdi
  40d79e:	49 39 c0             	cmp    r8,rax
  40d7a1:	72 5d                	jb     40d800 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f0>
  40d7a3:	c4 c1 7a 6f 75 00    	vmovdqu xmm6,XMMWORD PTR [r13+0x0]
  40d7a9:	49 83 c4 10          	add    r12,0x10
  40d7ad:	49 01 fd             	add    r13,rdi
  40d7b0:	c5 fa 7f 33          	vmovdqu XMMWORD PTR [rbx],xmm6
  40d7b4:	48 01 fb             	add    rbx,rdi
  40d7b7:	48 89 de             	mov    rsi,rbx
  40d7ba:	48 29 c6             	sub    rsi,rax
  40d7bd:	c5 fe 6f 3e          	vmovdqu ymm7,YMMWORD PTR [rsi]
  40d7c1:	c5 fe 7f 3b          	vmovdqu YMMWORD PTR [rbx],ymm7
  40d7c5:	48 01 cb             	add    rbx,rcx
  40d7c8:	4c 39 e2             	cmp    rdx,r12
  40d7cb:	0f 87 71 fe ff ff    	ja     40d642 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x432>
  40d7d1:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40d7d8:	4d 39 eb             	cmp    r11,r13
  40d7db:	72 1b                	jb     40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d7dd:	4d 39 e2             	cmp    r10,r12
  40d7e0:	0f 87 a9 fc ff ff    	ja     40d48f <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x27f>
  40d7e6:	48 8b 54 24 58       	mov    rdx,QWORD PTR [rsp+0x58]
  40d7eb:	48 39 54 24 60       	cmp    QWORD PTR [rsp+0x60],rdx
  40d7f0:	74 13                	je     40d805 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5f5>
  40d7f2:	66 0f 1f 44 00 00    	nop    WORD PTR [rax+rax*1+0x0]
  40d7f8:	c5 f8 77             	vzeroupper
  40d7fb:	e9 59 fa ff ff       	jmp    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d800:	49 89 f4             	mov    r12,rsi
  40d803:	eb d3                	jmp    40d7d8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5c8>
  40d805:	4c 89 d8             	mov    rax,r11
  40d808:	8b 54 24 6c          	mov    edx,DWORD PTR [rsp+0x6c]
  40d80c:	4c 29 e8             	sub    rax,r13
  40d80f:	48 39 c2             	cmp    rdx,rax
  40d812:	75 e4                	jne    40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d814:	48 8b 84 24 98 00 00 	mov    rax,QWORD PTR [rsp+0x98]
  40d81b:	00
  40d81c:	48 29 d8             	sub    rax,rbx
  40d81f:	48 39 c2             	cmp    rdx,rax
  40d822:	75 d4                	jne    40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d824:	4c 89 ee             	mov    rsi,r13
  40d827:	48 89 df             	mov    rdi,rbx
  40d82a:	c5 f8 77             	vzeroupper
  40d82d:	e8 3e 38 ff ff       	call   401070 <_init+0x70>
  40d832:	48 8b 94 24 80 00 00 	mov    rdx,QWORD PTR [rsp+0x80]
  40d839:	00
  40d83a:	49 ff c7             	inc    r15
  40d83d:	48 29 94 24 90 00 00 	sub    QWORD PTR [rsp+0x90],rdx
  40d844:	00
  40d845:	49 01 d6             	add    r14,rdx
  40d848:	44 39 bc 24 88 00 00 	cmp    DWORD PTR [rsp+0x88],r15d
  40d84f:	00
  40d850:	0f 87 7a fb ff ff    	ja     40d3d0 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x1c0>
  40d856:	c6 84 24 8f 00 00 00 	mov    BYTE PTR [rsp+0x8f],0x1
  40d85d:	01
  40d85e:	e9 f6 f9 ff ff       	jmp    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d863:	48 8b 54 24 60       	mov    rdx,QWORD PTR [rsp+0x60]
  40d868:	48 8b 7c 24 58       	mov    rdi,QWORD PTR [rsp+0x58]
  40d86d:	31 c0                	xor    eax,eax
  40d86f:	eb 12                	jmp    40d883 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x673>
  40d871:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40d878:	3d 00 00 00 40       	cmp    eax,0x40000000
  40d87d:	0f 87 75 ff ff ff    	ja     40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d883:	48 39 d7             	cmp    rdi,rdx
  40d886:	0f 86 6c ff ff ff    	jbe    40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d88c:	0f b6 32             	movzx  esi,BYTE PTR [rdx]
  40d88f:	48 ff c2             	inc    rdx
  40d892:	01 f0                	add    eax,esi
  40d894:	40 80 fe ff          	cmp    sil,0xff
  40d898:	74 de                	je     40d878 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x668>
  40d89a:	48 89 54 24 60       	mov    QWORD PTR [rsp+0x60],rdx
  40d89f:	83 c0 3f             	add    eax,0x3f
  40d8a2:	e9 fb fb ff ff       	jmp    40d4a2 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x292>
  40d8a7:	c4 c1 7a 6f 75 00    	vmovdqu xmm6,XMMWORD PTR [r13+0x0]
  40d8ad:	be 20 00 00 00       	mov    esi,0x20
  40d8b2:	c5 fa 7f 33          	vmovdqu XMMWORD PTR [rbx],xmm6
  40d8b6:	c4 c1 7a 6f 7d 10    	vmovdqu xmm7,XMMWORD PTR [r13+0x10]
  40d8bc:	c5 fa 7f 7b 10       	vmovdqu XMMWORD PTR [rbx+0x10],xmm7
  40d8c1:	83 f8 20             	cmp    eax,0x20
  40d8c4:	0f 86 43 fc ff ff    	jbe    40d50d <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x2fd>
  40d8ca:	89 f2                	mov    edx,esi
  40d8cc:	83 c6 20             	add    esi,0x20
  40d8cf:	48 8d 3c 13          	lea    rdi,[rbx+rdx*1]
  40d8d3:	4c 01 ea             	add    rdx,r13
  40d8d6:	c5 fa 6f 32          	vmovdqu xmm6,XMMWORD PTR [rdx]
  40d8da:	c5 fa 7f 37          	vmovdqu XMMWORD PTR [rdi],xmm6
  40d8de:	c5 fa 6f 7a 10       	vmovdqu xmm7,XMMWORD PTR [rdx+0x10]
  40d8e3:	c5 fa 7f 7f 10       	vmovdqu XMMWORD PTR [rdi+0x10],xmm7
  40d8e8:	39 f0                	cmp    eax,esi
  40d8ea:	77 de                	ja     40d8ca <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x6ba>
  40d8ec:	e9 1c fc ff ff       	jmp    40d50d <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x2fd>
  40d8f1:	c6 84 24 8f 00 00 00 	mov    BYTE PTR [rsp+0x8f],0x0
  40d8f8:	00
  40d8f9:	e9 5b f9 ff ff       	jmp    40d259 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x49>
  40d8fe:	48 8b 54 24 60       	mov    rdx,QWORD PTR [rsp+0x60]
  40d903:	31 c0                	xor    eax,eax
  40d905:	eb 0b                	jmp    40d912 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x702>
  40d907:	3d 00 00 00 40       	cmp    eax,0x40000000
  40d90c:	0f 87 e6 fe ff ff    	ja     40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d912:	48 39 54 24 58       	cmp    QWORD PTR [rsp+0x58],rdx
  40d917:	0f 86 db fe ff ff    	jbe    40d7f8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x5e8>
  40d91d:	0f b6 3a             	movzx  edi,BYTE PTR [rdx]
  40d920:	48 ff c2             	inc    rdx
  40d923:	01 f8                	add    eax,edi
  40d925:	40 80 ff ff          	cmp    dil,0xff
  40d929:	74 dc                	je     40d907 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x6f7>
  40d92b:	83 c0 41             	add    eax,0x41
  40d92e:	48 89 54 24 60       	mov    QWORD PTR [rsp+0x60],rdx
  40d933:	89 44 24 50          	mov    DWORD PTR [rsp+0x50],eax
  40d937:	e9 0e fc ff ff       	jmp    40d54a <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x33a>
  40d93c:	48 89 de             	mov    rsi,rbx
  40d93f:	48 2b 74 24 48       	sub    rsi,QWORD PTR [rsp+0x48]
  40d944:	83 7c 24 50 20       	cmp    DWORD PTR [rsp+0x50],0x20
  40d949:	ba 20 00 00 00       	mov    edx,0x20
  40d94e:	c5 fa 6f 36          	vmovdqu xmm6,XMMWORD PTR [rsi]
  40d952:	c5 fa 7f 33          	vmovdqu XMMWORD PTR [rbx],xmm6
  40d956:	c5 fa 6f 7e 10       	vmovdqu xmm7,XMMWORD PTR [rsi+0x10]
  40d95b:	c5 fa 7f 7b 10       	vmovdqu XMMWORD PTR [rbx+0x10],xmm7
  40d960:	0f 86 82 fc ff ff    	jbe    40d5e8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x3d8>
  40d966:	89 d0                	mov    eax,edx
  40d968:	83 c2 20             	add    edx,0x20
  40d96b:	48 8d 3c 03          	lea    rdi,[rbx+rax*1]
  40d96f:	48 01 f0             	add    rax,rsi
  40d972:	c5 fa 6f 30          	vmovdqu xmm6,XMMWORD PTR [rax]
  40d976:	c5 fa 7f 37          	vmovdqu XMMWORD PTR [rdi],xmm6
  40d97a:	c5 fa 6f 78 10       	vmovdqu xmm7,XMMWORD PTR [rax+0x10]
  40d97f:	c5 fa 7f 7f 10       	vmovdqu XMMWORD PTR [rdi+0x10],xmm7
  40d984:	3b 54 24 50          	cmp    edx,DWORD PTR [rsp+0x50]
  40d988:	72 dc                	jb     40d966 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x756>
  40d98a:	e9 59 fc ff ff       	jmp    40d5e8 <wide_copy_decode(unsigned char const*, unsigned long, unsigned char*, unsigned long)+0x3d8>

Disassembly of section __libc_freeres_fn:

Disassembly of section .fini:
